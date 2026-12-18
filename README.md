# Nex

Репозиторий Nex World: тексты, песни, промпты, лор и прототип serverless-агентов с памятью.

## Структура

```
Nex/
├── texts/          проза, заметки, монологи и тексты
├── songs/          тексты песен
├── prompts/        промпты для генерации изображений и видео
├── lore/           лор, персонажи, хронология, концепты
└── baseai-clone/   прототип BaseAI-подобного фреймворка агентов с памятью
```

| Папка | Содержимое |
|---|---|
| `texts/` | Проза, заметки, монологи и тексты Nex World (`.md`) |
| `songs/` | Тексты песен: куплет / прехорус / припев / бридж (`.md`) |
| `prompts/` | Промпты для изображений, видео и образов, в т.ч. Grok Imagine (`.md`) |
| `lore/` | Лор Nex World, персонажи, хронология, концепты (`.md`) |
| `baseai-clone/` | FastAPI-прототип: пайпы, системный промпт, инструменты, RAG-память (Chroma/Qdrant), провайдеры xAI/OpenAI/Anthropic/mock |

## baseai-clone: быстрый старт

```bash
cd baseai-clone
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

Swagger: http://localhost:8000/docs. Без ключей — пайп с `"provider": "mock"`. Для Grok: `XAI_API_KEY` (см. `.env.example`).

Тесты:

```bash
cd baseai-clone && pytest -q
```

Docker (API + Qdrant):

```bash
cd baseai-clone && cp .env.example .env && docker compose up --build
```

Подробнее: [baseai-clone/README.md](baseai-clone/README.md), спецификация: [baseai-clone/SPEC.md](baseai-clone/SPEC.md).
