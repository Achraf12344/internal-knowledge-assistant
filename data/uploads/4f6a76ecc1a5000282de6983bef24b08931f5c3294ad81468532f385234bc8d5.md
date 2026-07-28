# Internal Knowledge Assistant

FastAPI scaffold for a mini RAG project.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
uvicorn app.main:app --reload
```

## Health check

`GET /health`
