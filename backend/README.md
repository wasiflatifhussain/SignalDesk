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

## Phase 1 Portfolio API

Phase 1 used manual/mock current prices before market data integration.

Endpoints:

```text
GET    /api/portfolio
POST   /api/holdings
PATCH  /api/holdings/{holding_id}
DELETE /api/holdings/{holding_id}
```

Create holding payload:

```json
{
  "ticker": "AAPL",
  "quantity": 20,
  "average_cost": 180
}
```

## Phase 2 Market Data API

Phase 2 adds Alpha Vantage-backed market data. Holdings are only added after a current market price is fetched successfully.

Set the API key in `backend/.env`:

```text
ALPHA_VANTAGE_API_KEY=your_key_here
```

Refresh all portfolio market data:

```text
POST /api/market/refresh
```

Refresh one ticker already in the portfolio:

```text
POST /api/market/refresh/{ticker}
```

Alpha Vantage functions used:

* `GLOBAL_QUOTE` for latest quote and previous close
* `OVERVIEW` for company name, sector, industry, exchange, and currency
* `TIME_SERIES_DAILY` for historical prices when risk/report generation needs price history

Market data is DB-first. Loading `/api/portfolio` reads saved holdings, quotes, and company
profiles from Postgres and does not call Alpha Vantage. Refresh and add-holding flows reuse saved
provider data until it becomes stale:

```text
Quotes: 24 hours
Company profiles: 90 days
Historical prices: 24 hours
```

If the API key is missing or rate-limited, adding or refreshing market data returns an error instead of creating unsupported pricing data.
