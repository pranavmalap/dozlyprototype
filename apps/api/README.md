# apps/api

FastAPI backend for DenkByte.

## Run locally (against Compose Postgres)

```bash
# from repo root
docker compose up -d postgres

cd apps/api
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp ../../.env.example ../../.env   # once
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Health: http://localhost:8000/health
- DB check: http://localhost:8000/health/db
- Docs: http://localhost:8000/docs

## Run in Docker

```bash
docker compose up -d postgres api
```
