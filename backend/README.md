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
LOG_LEVEL=INFO
DATABASE_URL=postgresql+psycopg://signaldeck:signaldeck@localhost:5432/signaldeck
REDIS_URL=redis://localhost:6379/0
MARKET_DATA_PROVIDER=alpha_vantage
ALPHA_VANTAGE_API_KEY=
AI_PROVIDER=openrouter
OPENROUTER_ENABLED=true
OPENROUTER_API_KEY=
OPENROUTER_REPORT_MODEL=qwen/qwen3.6-plus
OPENROUTER_REPAIR_MODEL=qwen/qwen3.6-flash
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

Phase 2 adds provider-backed market data through the market data provider adapter. The current
adapter is Alpha Vantage. Holdings are only added after a current market price is fetched successfully.

Set the provider and API key in `backend/.env`:

```text
MARKET_DATA_PROVIDER=alpha_vantage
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

Redis is used below the DB-backed market data layer. Postgres stores normalized, durable market
data used by portfolio/risk/report logic. Redis stores short-lived raw Alpha Vantage responses and
temporary rate-limit locks.

Refresh flow:

```text
Route
-> check Postgres normalized data first
-> if fresh, return Postgres data
-> if missing/stale, enter provider layer
-> provider checks Redis raw-response cache
-> if Redis misses, call Alpha Vantage
-> save normalized data to Postgres and raw response to Redis
```

Redis examples:

```text
alpha:quote:MSFT
alpha:profile:MSFT
alpha:history:MSFT:daily:compact
rate-limit:alpha-vantage
```

If Redis is unavailable, the app still runs. Provider response caching is skipped and the Alpha
Vantage rate limiter falls back to an in-process limiter, which is fine for local development but
weaker for multi-worker production.

If the API key is missing or rate-limited, adding or refreshing market data returns an error instead of creating unsupported pricing data.

## Phase 3 Risk Metrics API

Risk metrics are deterministic and use the portfolio holdings plus stored market data.

```text
GET /api/portfolio/risk-snapshot
```

The endpoint returns:

* largest holding concentration
* top 3 holdings concentration
* sector exposure
* annualized volatility
* maximum drawdown
* worst recent holding return
* data coverage warnings when historical prices are incomplete

Historical prices are refreshed through the DB-backed market data layer only when stale or missing.
Volatility and drawdown are coverage-aware: by default at least 80% of portfolio value must have
usable historical prices, configured by `RISK_HISTORY_MIN_COVERAGE`. If coverage is lower, those
history-based metrics return `unavailable` with a warning instead of showing a partial portfolio
estimate as if it were complete.

Quote refreshes use cached data conservatively. If a quote exists but is stale and the provider
refresh fails, the API can continue using the latest cached quote and returns a warning. If no quote
exists for a ticker, adding that holding still fails because the portfolio cannot be valued.

## Phase 4A User Ownership Foundation

Phase 4A adds portfolio ownership before reports and copilot conversations are built.

Current behavior:

* `users` stores local app users.
* `portfolios.user_id` ties each portfolio to an owner.
* Portfolio, market refresh, and risk routes load the current user's portfolio.
* `get_current_user()` verifies Supabase bearer tokens when the frontend sends one.
* If no bearer token is sent, API requests return `401 Authentication is required.`
* For local smoke tests only, setting `AUTH_ALLOW_DEMO_FALLBACK=true` makes `get_current_user()` return a configurable seeded demo user.
* Market data tables remain global/shared across users.

Supabase backend settings:

```text
AUTH_ALLOW_DEMO_FALLBACK=false
AUTH_EXTERNAL_PROVIDER=supabase
SUPABASE_PROJECT_URL=https://your-project-ref.supabase.co
SUPABASE_JWT_ISSUER=https://your-project-ref.supabase.co/auth/v1
SUPABASE_JWT_AUDIENCE=authenticated
```

Optional local demo fallback settings:

```text
AUTH_ALLOW_DEMO_FALLBACK=true
DEMO_USER_EXTERNAL_ID=demo-local-user
DEMO_USER_EMAIL=demo@signaldeck.local
DEMO_USER_DISPLAY_NAME=Demo User
DEFAULT_PORTFOLIO_NAME=Primary Portfolio
```

When demo fallback is enabled, existing local databases are attached to the demo user during dev
initialization so you do not need to reset Postgres for smoke tests.

When a Supabase user signs in, the frontend sends the access token as:

```text
Authorization: Bearer <supabase_access_token>
```

The backend verifies that JWT against the Supabase JWKS endpoint and maps the `sub` claim to a local
`users.external_id` value in the form `<AUTH_EXTERNAL_PROVIDER>:<sub>`, which defaults to
`supabase:<sub>`.

Auth flow:

```text
Supabase email/password sign-in
-> Supabase returns a browser session with an access-token JWT
-> frontend reads the current Supabase session
-> frontend sends Authorization: Bearer <jwt> on API requests
-> FastAPI verifies the JWT signature, issuer, audience, expiry, and subject
-> FastAPI maps JWT sub to users.external_id = <AUTH_EXTERNAL_PROVIDER>:<sub>
-> portfolio queries use portfolios.user_id == current_user.id
```

The FastAPI backend does not read auth cookies. It trusts only a verified bearer JWT. Supabase may
manage the browser session internally, but backend authorization is based on the `Authorization`
header.

Before public deployment, keep:

```text
AUTH_ALLOW_DEMO_FALLBACK=false
```

That keeps unauthenticated API requests on the real-auth path.

## Phase 5 Report Data Pipeline

Reports preserve deterministic evidence and add an OpenRouter-generated Phase 6A analysis when
`OPENROUTER_API_KEY` is configured. If OpenRouter is disabled, missing, or returns invalid output,
the backend stores a deterministic fallback analysis instead of failing the report.

```text
POST /api/reports/run
GET /api/reports/{report_id}
```

`POST /api/reports/run` loads the current user's portfolio, computes the existing risk snapshot,
fetches provider news sentiment per top-weighted holding, ranks news by relevance, sentiment,
recency, and holding weight, then stores a structured `report_json` record. Phase 6A sends that
saved deterministic evidence to OpenRouter, validates the structured response with Pydantic, and
stores the result under `report_json.ai_analysis`.

News fetch settings:

```text
REPORT_NEWS_MAX_TICKERS=5
NEWS_FETCH_LIMIT_PER_TICKER=50
NEWS_MAX_AGE_DAYS=10
NEWS_MIN_ARTICLES_PER_TICKER=3
REPORT_NEWS_MAX_PER_TICKER=3
REPORT_NEWS_RANKED_LIMIT=50
REPORTS_LIST_LIMIT=50
ALPHA_VANTAGE_NEWS_TTL_SECONDS=1800
```

The news pipeline queries one ticker at a time because Alpha Vantage treats comma-separated tickers
as a simultaneous-match filter. Articles are cached globally in `news_articles` and
`news_article_tickers`, reused across portfolios until they are stale, then deduplicated by URL
before report-time ranking. The saved report preserves ticker sentiment score, sentiment label,
relevance score, holding weight, deterministic sentiment exposure, and a news risk score so
Phase 6 can explain the evidence without refetching it.

The saved report includes:

* report header and portfolio summary
* ranked deterministic risk drivers
* Alpha Vantage news impact cards
* holding-level notes
* data coverage warnings
* AI executive summary, risk explanations, news impact explanations, holding notes, briefing, and
  suggested questions under `report_json.ai_analysis`
* AI generation metadata and fallback reason under `report_json.ai_metadata`

Report access is user-scoped through `portfolios.user_id`. A user cannot load another user's report.
