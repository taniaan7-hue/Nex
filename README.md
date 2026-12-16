# Nex BaseAI

Минимальный прототип фреймворка в духе BaseAI/Langbase: serverless-агенты (пайпы) с системным промптом, инструментами и RAG-памятью. FastAPI + Chroma/Qdrant, провайдеры xAI Grok (по умолчанию), OpenAI, Anthropic и mock. Подробности — в [SPEC.md](SPEC.md).

## Локальный запуск

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # опционально: вписать XAI_API_KEY и выполнить export $(cat .env | xargs)
uvicorn app.main:app --port 8000
```

Swagger: http://localhost:8000/docs

Пример без ключей (mock):

```bash
PIPE=$(curl -s -X POST localhost:8000/pipes -H 'Content-Type: application/json' \
  -d '{"name":"demo","provider":"mock","tools":[{"name":"calculator"}]}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
curl -s -X POST localhost:8000/pipes/$PIPE/memory -H 'Content-Type: application/json' -d '{"texts":["Некс — персонаж с серебряными волосами"]}'
curl -s -X POST localhost:8000/pipes/$PIPE/run -H 'Content-Type: application/json' -d '{"input":"Кто такой Некс?","session_id":"s1"}'
curl -s -X POST localhost:8000/pipes/$PIPE/run -H 'Content-Type: application/json' -d '{"input":"2 + 3 * 4"}'
```

Для Grok: задать `XAI_API_KEY` и создать пайп без `provider` (по умолчанию `xai`).

Тесты: `pytest -q`

## Docker (Qdrant)

```bash
cp .env.example .env
docker compose up --build
```

API: http://localhost:8000, Qdrant: http://localhost:6333.
