# SignalDesk Backend

FastAPI backend for portfolio data, market data, risk metrics, AI report generation, and report-grounded copilot APIs.

## Requirements

* Python 3.12+
* PostgreSQL and Redis from the root `docker-compose.yml`

## First-Time Setup

Run from the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e "backend[dev]"
cp backend/.env.example backend/.env
```

Start local infrastructure from the project root:

```bash
docker compose up -d
```

## Start Backend Server

Use a separate terminal:

```bash
source .venv/bin/activate
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URL:

```text
http://127.0.0.1:8000
```

Interactive API docs:

```text
http://127.0.0.1:8000/docs
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

Expected response:

```json
{"status":"ok","service":"SignalDesk API","env":"development"}
```

## Useful Commands

Run Python syntax check:

```bash
python3 -m compileall -q backend/app
```

Run tests later:

```bash
source .venv/bin/activate
pytest backend
```

## Environment Variables

Backend variables live in `backend/.env`.

Important variables:

```text
APP_ENV=development
DATABASE_URL=postgresql+psycopg://signaldeck:signaldeck@localhost:5432/signaldeck
REDIS_URL=redis://localhost:6379/0
ALPHA_VANTAGE_API_KEY=
OPENROUTER_API_KEY=
```
