# SignalDesk Backend

The backend is a FastAPI application for portfolio persistence, market data ingestion, deterministic risk metrics, AI report generation, report-grounded copilot answers, usage limiting, and Supabase-backed ownership enforcement.

## Tech Stack

| Area | Tools |
| --- | --- |
| API | FastAPI |
| Persistence | SQLAlchemy, PostgreSQL |
| Cache | Redis |
| Auth | Supabase JWT verification |
| Market Data | Alpha Vantage through a provider adapter |
| AI | OpenRouter |
| Tests | Pytest |
| Tooling | Ruff, compileall |

## Local Setup

### Requirements

- Python 3.12+
- PostgreSQL and Redis, usually from the root `docker-compose.yml`
- Supabase project credentials for auth
- Alpha Vantage API key for market data and news
- OpenRouter API key for report and copilot features

### First-Time Local Setup

Run from the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e "backend[dev]"
cp backend/.env.example backend/.env
```

Fill in `backend/.env` with database, Redis, Supabase, Alpha Vantage, and OpenRouter values before starting the server.

### Start The Backend

```bash
source .venv/bin/activate
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URLs:

```text
API:    http://127.0.0.1:8000
Docs:   http://127.0.0.1:8000/docs
Health: http://127.0.0.1:8000/health
```

## Docker Setup

The backend process runs locally through Python. Docker Compose is used for local PostgreSQL and Redis.

Start infrastructure from the project root:

```bash
docker compose up -d
```

The included Docker Compose file exposes PostgreSQL on port `5433` and Redis on port `6379`.

```text
DATABASE_URL=postgresql+psycopg://signaldeck:signaldeck@localhost:5433/signaldeck
REDIS_URL=redis://localhost:6379/0
```

## Useful Commands

Run all backend tests:

```bash
source .venv/bin/activate
pytest backend
```

Run a focused test file:

```bash
source .venv/bin/activate
pytest backend/tests/test_copilot.py -q
```

Run Ruff:

```bash
source .venv/bin/activate
ruff check backend/app backend/tests
```

Run a syntax-only check:

```bash
python3 -m compileall -q backend/app
```

## Environment Variables

Backend variables live in `backend/.env`.

### Core App

```text
APP_ENV=development
LOG_LEVEL=INFO
DATABASE_URL=postgresql+psycopg://signaldeck:signaldeck@localhost:5433/signaldeck
REDIS_URL=redis://localhost:6379/0
CORS_ORIGINS=
CORS_ORIGIN_REGEX=https?://(localhost|127\.0\.0\.1):\d+
```

### Market Data

```text
MARKET_DATA_PROVIDER=alpha_vantage
ALPHA_VANTAGE_API_KEY=
ALPHA_VANTAGE_MIN_SECONDS_BETWEEN_REQUESTS=1.1
ALPHA_VANTAGE_QUOTE_TTL_SECONDS=900
ALPHA_VANTAGE_PROFILE_TTL_SECONDS=604800
ALPHA_VANTAGE_HISTORY_TTL_SECONDS=43200
ALPHA_VANTAGE_NEWS_TTL_SECONDS=1800
```

### Reporting And News Selection

```text
REPORT_NEWS_MAX_TICKERS=5
NEWS_FETCH_LIMIT_PER_TICKER=50
NEWS_MAX_AGE_DAYS=10
NEWS_MIN_ARTICLES_PER_TICKER=3
REPORT_NEWS_MAX_PER_TICKER=3
REPORT_NEWS_RANKED_LIMIT=50
REPORTS_LIST_LIMIT=50
```

### Risk Calculation

```text
RISK_LOOKBACK_DAYS=90
RISK_TRADING_DAYS_PER_YEAR=252
RISK_HISTORY_MIN_COVERAGE=0.8
```

### Copilot And Conversation Memory

```text
COPILOT_RECENT_MESSAGE_LIMIT=6
COPILOT_SUMMARY_TRIGGER_MESSAGE_COUNT=10
COPILOT_MAX_MESSAGE_LENGTH=4000
```

### Usage Limits

```text
USAGE_LIMIT_REPORT_RUNS_PER_USER_PER_DAY=5
USAGE_LIMIT_COPILOT_MESSAGES_PER_USER_PER_DAY=30
USAGE_LIMIT_MARKET_REFRESHES_PER_USER_PER_DAY=10
USAGE_LIMIT_GLOBAL_AI_ACTIONS_PER_DAY=100
USAGE_LIMIT_GLOBAL_EXPENSIVE_ACTIONS_PER_DAY=200
USAGE_MARKET_REFRESH_COOLDOWN_SECONDS=120
```

### Auth

```text
AUTH_ALLOW_DEMO_FALLBACK=false
AUTH_EXTERNAL_PROVIDER=supabase
SUPABASE_PROJECT_URL=https://your-project-ref.supabase.co
SUPABASE_JWT_ISSUER=https://your-project-ref.supabase.co/auth/v1
SUPABASE_JWT_AUDIENCE=authenticated
```

### AI

```text
AI_PROVIDER=openrouter
OPENROUTER_ENABLED=true
OPENROUTER_API_KEY=
OPENROUTER_REPORT_MODEL=qwen/qwen3.6-plus
OPENROUTER_REPAIR_MODEL=qwen/qwen3.6-flash
OPENROUTER_COPILOT_MODEL=qwen/qwen3.6-plus
OPENROUTER_COPILOT_INSTANT_MODEL=qwen/qwen3.6-flash
OPENROUTER_COPILOT_THINKING_MODEL=qwen/qwen3.6-plus
OPENROUTER_COPILOT_MAX_TOKENS=1800
OPENROUTER_COPILOT_SUMMARY_MODEL=qwen/qwen3.6-flash
OPENROUTER_COPILOT_SUMMARY_MAX_TOKENS=700
OPENROUTER_USE_REVIEW_PASS=false
OPENROUTER_REVIEW_MODEL=deepseek/deepseek-r1
OPENROUTER_REVIEW_MAX_TOKENS=2500
OPENROUTER_TEMPERATURE=0.2
OPENROUTER_MAX_TOKENS=4000
OPENROUTER_REQUEST_TIMEOUT_SECONDS=60
OPENROUTER_SITE_URL=http://localhost:3000
OPENROUTER_APP_TITLE=SignalDesk
```

### Optional Demo Fallback

```text
DEMO_USER_EXTERNAL_ID=demo-local-user
DEMO_USER_EMAIL=demo@signaldeck.local
DEMO_USER_DISPLAY_NAME=Demo User
DEFAULT_PORTFOLIO_NAME=Primary Portfolio
```

## Backend Structure

```text
backend/app/api/              Route handlers and HTTP dependencies
backend/app/api/routes/       Portfolio, market, risk, reports, copilot, health routes
backend/app/core/             Settings and logging
backend/app/db/               SQLAlchemy engine, session, table initialization
backend/app/models/           Persistent database models
backend/app/schemas/          Request and response schemas
backend/app/services/         Portfolio, market, risk, report, copilot, auth, usage logic
backend/app/services/ai/      OpenRouter client and AI registry
backend/app/services/providers/ Provider abstraction and Alpha Vantage adapter
backend/app/services/report_prompts/ Report prompt modules
backend/tests/                Backend tests
```

## Runtime Architecture

### Auth and ownership

The frontend signs users in through Supabase and sends `Authorization: Bearer <access_token>` on API requests. The backend verifies the JWT, maps the external identity to a local `users` row, and scopes portfolios, reports, copilot conversations, and usage events through that owner.

### Portfolio and market data

Portfolio holdings are user-owned. Market quotes, company profiles, historical prices, and news are global provider-backed records that can be reused across users. Portfolio responses are enriched with saved market context and derived backend calculations before reaching the frontend.

### Deterministic risk

Risk metrics are computed from stored holdings, quotes, profiles, and historical prices. AI is not involved in concentration, sector exposure, volatility, drawdown, recent-return, label, or coverage-warning calculations.

### Report generation

Report runs assemble deterministic portfolio evidence, ranked news, and risk context into a structured report artifact. OpenRouter generates validated report sections, repair logic handles invalid model output, deterministic fallback content is stored when AI fails, and an optional review pass can add confidence and skeptical checks.

### Report copilot

Copilot conversations belong to a report. The answer service builds context from the saved report artifact, rolling summary, recent messages, and the current question. Responses are validated into structured assistant messages with citations, confidence, and `needs_more_data`.

### Usage limits

Expensive actions are logged as `usage_events`. The limiter uses those events to enforce per-user daily limits, optional global safety caps, and refresh cooldowns.

## Data Model

| Area | Tables |
| --- | --- |
| Users | `users` |
| Portfolios | `portfolios`, `holdings` |
| Market data | `market_quotes`, `company_profiles`, `historical_prices` |
| News | `news_articles`, `news_article_tickers` |
| Reports | `reports`, `report_sources` |
| Copilot | `copilot_conversations`, `copilot_messages` |
| Usage limits | `usage_events` |

## API Surface

| Area | Routes |
| --- | --- |
| Health | `GET /health` |
| Portfolio | `GET /api/portfolio`, `POST /api/holdings`, `PATCH /api/holdings/{holding_id}`, `DELETE /api/holdings/{holding_id}` |
| Market data | `POST /api/market/refresh`, `POST /api/market/refresh/{ticker}` |
| Risk | `GET /api/portfolio/risk-snapshot` |
| Reports | `POST /api/reports/run`, `GET /api/reports`, `GET /api/reports/{report_id}` |
| Copilot | `GET /api/reports/{report_id}/messages`, `POST /api/reports/{report_id}/messages` |

## Failure Handling

Backend flows are designed to degrade gracefully where possible:

- stale quote fallback when provider refresh fails
- stale news fallback when fresh coverage is unavailable
- unavailable risk metrics when history coverage is too low
- deterministic report fallback when AI generation fails
- saved fallback copilot message when answer generation fails
- structured usage-limit errors for blocked expensive actions
- sanitized user-facing errors instead of raw provider traces

## Testing Strategy

Backend tests currently cover portfolio ownership, market usage behavior, risk metrics, risk endpoint output, report generation, copilot flows, validators, and usage limits.

```bash
source .venv/bin/activate
pytest backend
```
