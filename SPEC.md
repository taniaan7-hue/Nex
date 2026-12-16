# Nex BaseAI — спецификация прототипа

Минимальный аналог BaseAI/Langbase: serverless-агенты («пайпы») с системным промптом, параметрами генерации, инструментами и RAG-памятью между сессиями. Локальный прототип, без деплоя на прод.

## Структура проекта

```
nex-baseai/
├── app/
│   ├── main.py              # FastAPI-приложение и эндпоинты
│   ├── config.py            # настройки из переменных окружения
│   ├── models.py            # pydantic-схемы
│   ├── storage.py           # хранилище пайпов (JSON-файл)
│   ├── runner.py            # выполнение пайпа: RAG → LLM → tools → запись в память
│   ├── tools.py             # реестр встроенных инструментов
│   ├── providers/
│   │   ├── base.py          # интерфейс LLMProvider, LLMResponse, ToolCall
│   │   ├── openai_compat.py # xAI Grok и OpenAI (Chat Completions)
│   │   ├── anthropic.py     # Anthropic Messages API
│   │   └── mock.py          # mock без ключей
│   └── memory/
│       ├── embeddings.py    # hash-эмбеддер (офлайн) + опциональные provider-эмбеддинги
│       └── store.py         # ChromaStore, QdrantStore, выбор бэкенда
├── tests/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── SPEC.md
└── README.md
```

## Ключевые модули

| Модуль | Назначение |
|---|---|
| `storage.PipeStore` | CRUD пайпов в `DATA_DIR/pipes.json`, атомарная запись, блокировка |
| `providers.get_provider(name)` | фабрика провайдеров: `xai`, `openai`, `anthropic`, `mock` |
| `providers.base.LLMProvider` | `chat(messages, model, temperature, max_tokens, tools)`; `tool_result_messages()` формирует сообщения с результатами инструментов в формате провайдера |
| `memory.store.get_memory_store()` | `ChromaStore` (PersistentClient) или `QdrantStore` по `VECTOR_BACKEND`; у Qdrant `QDRANT_URL=:memory:` включает in-memory режим |
| `memory.embeddings` | `HashEmbedder`: детерминированный hashing по словам и символьным триграммам, L2-нормировка, без ключей и загрузок; опционально `EMBEDDING_PROVIDER=openai|xai` |
| `tools` | реестр `get_time`, `calculator` (безопасный разбор AST); пайп включает их по имени, прочие определения инструментов передаются модели, но на сервере не исполняются |
| `runner.run_pipe` | собирает контекст, подмешивает память, вызывает модель, крутит цикл tool calling, сохраняет обмен в память |

## Поток выполнения `POST /pipes/{id}/run`

1. Вход: `messages` или `input` (+ опционально `session_id`, `temperature`, `max_tokens`).
2. Если `memory_enabled`: поиск `MEMORY_TOP_K` ближайших записей в коллекции пайпа по последнему сообщению пользователя; найденное добавляется в system prompt блоком `<memory>…</memory>`.
3. Вызов провайдера пайпа с `system_prompt`, историей, `temperature`, `max_tokens`, инструментами.
4. Если модель вернула tool calls — исполняются встроенные инструменты, результаты отправляются модели; до `MAX_TOOL_ITERATIONS` итераций.
5. Если `memory_enabled`: обмен `User: … / Assistant: …` сохраняется в память с `session_id`.
6. Ответ: `output`, `tool_calls`, `memory_used`, `memory_stored`, `usage`, `session_id`.

## API-эндпоинты

| Метод | Путь | Описание |
|---|---|---|
| GET | `/health` | статус, `vector_backend`, доступность памяти |
| GET | `/tools` | список встроенных инструментов |
| POST | `/pipes` | создать пайп (201) |
| GET | `/pipes` | список пайпов |
| GET | `/pipes/{id}` | получить пайп |
| PATCH | `/pipes/{id}` | частично обновить пайп |
| DELETE | `/pipes/{id}` | удалить пайп и его коллекцию памяти (204) |
| POST | `/pipes/{id}/run` | выполнить пайп |
| POST | `/pipes/{id}/memory` | добавить документы в память пайпа (201) |
| POST | `/pipes/{id}/memory/query` | семантический поиск по памяти пайпа |
| GET | `/docs` | OpenAPI/Swagger |

Ошибки: 404 — пайп не найден, 422 — невалидное тело, 502 — ошибка провайдера или отсутствует API-ключ.

## Модель данных

**Pipe**

| Поле | Тип | По умолчанию |
|---|---|---|
| `id` | str | генерируется |
| `name` | str | обязательно |
| `system_prompt` | str | `You are a helpful assistant.` |
| `provider` | `xai \| openai \| anthropic \| mock` | `DEFAULT_PROVIDER` (`xai`) |
| `model` | str | `DEFAULT_MODEL` для xai, иначе модель по умолчанию провайдера |
| `temperature` | float 0..2 | 0.7 |
| `max_tokens` | int | 1024 |
| `tools` | list[object] — определения функций в формате OpenAI (`{type: function, function: {...}}`) или плоском (`{name, description, parameters}`) | `[]` |
| `memory_enabled` | bool | true |
| `memory_collection` | str | `pipe_{id}` |
| `created_at`, `updated_at` | ISO datetime | |

**Запись памяти**: `id`, `text`, вектор; метаданные `type` (`document` \| `exchange`), `session_id`, `pipe_id`, `created_at`, произвольные поля документа. Поиск — cosine similarity, `score` = косинусная близость.

**RunRequest**: `messages?: [{role, content}]`, `input?: str`, `session_id?`, `temperature?`, `max_tokens?`.

**MemoryAddRequest**: `texts?: [str]` и/или `documents?: [{text, metadata?}]`. **MemoryQueryRequest**: `query`, `top_k` (1..50).

## Конфигурация (env)

| Переменная | По умолчанию | Описание |
|---|---|---|
| `XAI_API_KEY` | — | ключ xAI |
| `OPENAI_API_KEY` | — | ключ OpenAI (и для эмбеддингов) |
| `ANTHROPIC_API_KEY` | — | ключ Anthropic |
| `DEFAULT_PROVIDER` | `xai` | провайдер нового пайпа |
| `DEFAULT_MODEL` | `grok-4` | модель нового xai-пайпа |
| `VECTOR_BACKEND` | `chroma` | `chroma` \| `qdrant` |
| `DATA_DIR` | `./data` | каталог `pipes.json` и Chroma |
| `CHROMA_PATH` | `DATA_DIR/chroma` | путь Chroma |
| `QDRANT_URL` | `http://localhost:6333` | адрес Qdrant; `:memory:` — in-memory |
| `QDRANT_API_KEY` | — | ключ Qdrant (опционально) |
| `EMBEDDING_PROVIDER` | `hash` | `hash` \| `openai` \| `xai` |
| `EMBEDDING_MODEL` | — | модель эмбеддингов (для `xai` обязательна) |
| `EMBEDDING_DIM` | 256 | размерность hash-эмбеддинга |
| `MEMORY_TOP_K` | 4 | сколько записей памяти подмешивать |
| `MEMORY_MIN_SCORE` | 0.1 | минимальная близость записи памяти для попадания в контекст |
| `MAX_TOOL_ITERATIONS` | 5 | лимит итераций tool calling |
| `REQUEST_TIMEOUT` | 60 | таймаут запроса к провайдеру, сек |

## Запуск

Локально (Chroma):

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
pytest -q
```

Docker (Qdrant):

```bash
cp .env.example .env
docker compose up --build
```

## Ограничения прототипа

- Нет аутентификации, стриминга, истории диалога на стороне сервера (историю передаёт клиент в `messages`).
- Hash-эмбеддер лексический: подходит для прототипа, для качества нужен `EMBEDDING_PROVIDER=openai`.
- Смена `EMBEDDING_PROVIDER`/размерности требует пересоздания коллекций.
- Для serverless-деплоя (позже) локальный Chroma на диске не подходит — использовать Qdrant/облачную векторную БД.
