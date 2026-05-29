# SignalDesk Backend

The backend is a FastAPI application responsible for portfolio persistence, market data ingestion and caching, deterministic risk calculations, report generation, report-grounded copilot answers, usage limiting, and Supabase-backed ownership enforcement.

This README is intentionally detailed. It is meant to serve as both a setup guide and a future architecture reference.

## Tech Stack

- **FastAPI** for HTTP APIs and interactive Swagger docs
- **SQLAlchemy ORM** for data modeling and persistence
- **PostgreSQL** for durable application storage
- **Redis** for short-lived provider caching and rate-limit coordination
- **Supabase Auth** for user identity
- **OpenRouter** for AI report generation, review, and copilot answers
- **Alpha Vantage** for quotes, company metadata, historical prices, and news sentiment
- **Pytest** for backend test coverage

## Why This Stack Was Chosen

### FastAPI

FastAPI keeps the backend API-first, easy to test, and easy to demo through `/docs`. That matters for a project like SignalDesk because most of the value lives in structured backend workflows rather than server-rendered pages.

### PostgreSQL

Postgres is the source of truth for portfolios, holdings, saved market data, reports, copilot history, and usage events. This project needs relational joins, durable history, and easy inspection during development, all of which fit Postgres well.

### Redis

Redis is used only for short-lived caching and provider coordination. It improves freshness and reduces repeated Alpha Vantage calls, but it is not the system of record. If Redis is unavailable, the app still works with degraded caching behavior.

### Supabase Auth

Supabase is used only for identity in this app. The backend verifies Supabase JWTs and maps them to local `users` rows. This keeps authentication outsourced while preserving a local application data model.

### OpenRouter

OpenRouter allows the report and copilot layers to stay model-configurable. Different tasks use different models because the cost/latency trade-offs are different:

- larger model for report synthesis
- fast model for repairs or summary compaction
- instant vs thinking model split for copilot

### Alpha Vantage

Alpha Vantage provides a single external market-data provider for quotes, profiles, historical prices, and news sentiment. That keeps the initial provider layer narrow and easier to reason about.

## Local Setup

### Requirements

- Python 3.12+
- PostgreSQL and Redis running through the root `docker-compose.yml`
- A Supabase project for auth
- An OpenRouter API key for AI features
- An Alpha Vantage API key for market data and news

### First-Time Setup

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

If using the included Docker Compose file, PostgreSQL is exposed on port `5433`, so the backend `DATABASE_URL` should point there:

```text
DATABASE_URL=postgresql+psycopg://signaldeck:signaldeck@localhost:5433/signaldeck
REDIS_URL=redis://localhost:6379/0
```

### Start The Backend

```bash
source .venv/bin/activate
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URLs:

```text
API:   http://127.0.0.1:8000
Docs:  http://127.0.0.1:8000/docs
Health http://127.0.0.1:8000/health
```

## Useful Commands

Run tests:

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
backend/app/api/         Route handlers and HTTP dependencies
backend/app/core/        Settings and logging
backend/app/db/          SQLAlchemy engine/session/init
backend/app/models/      Persistent database models
backend/app/schemas/     API response/request schemas
backend/app/services/    Business logic and provider orchestration
backend/tests/           Integration and service-level tests
```

## Data Model And Storage Design

### 1. Users

**Table:** `users`
**Purpose:** local application owner record tied to Supabase identity

The backend does not store passwords. Supabase handles authentication. The backend stores a local user row so the rest of the application can safely relate portfolios, usage events, and ownership checks to an internal ID.

### 2. Portfolios And Holdings

**Tables:** `portfolios`, `holdings`

What is stored:

- one or more portfolios per user
- holding ticker, quantity, average cost
- `mock_current_price` as the legacy/manual fallback field from early phases

Why this design:

- holdings are user-owned and should cascade when the portfolio is deleted
- ticker uniqueness is scoped to a portfolio using `uq_portfolio_ticker`
- current market value is not permanently duplicated inside holdings because live price context is read from the market-data tables

### 3. Market Data

**Tables:** `market_quotes`, `company_profiles`, `historical_prices`

What is stored:

- latest normalized quote per ticker
- latest normalized company profile per ticker
- historical daily prices per ticker/date
- provider name and fetched timestamp
- raw provider payloads for inspection/debugging

Why this design:

- quotes, profiles, and history are globally shareable across users
- durable normalized market data in Postgres keeps the app DB-first
- provider calls are reused instead of repeated on every portfolio load
- raw responses are retained for debugging provider parsing issues

### 4. News

**Tables:** `news_articles`, `news_article_tickers`

What is stored:

- article title, URL, summary, source, published date
- overall sentiment
- per-ticker relevance and ticker-level sentiment
- raw provider payload

Why this design:

- articles often relate to multiple tickers, so a join table is cleaner than denormalized arrays
- report generation needs to rank news by portfolio relevance, which depends on ticker-level metadata
- cached news should survive app restarts and be reusable across reports

### 5. Reports

**Tables:** `reports`, `report_sources`

What is stored:

- report status, generated timestamp, provider/model metadata
- full saved structured report JSON
- sanitized failure message if generation fails
- source rows linked to the report

Why this design:

- the report is a saved artifact, not an ephemeral response
- the copilot is designed to answer from the saved report, not to recompute analysis from scratch
- persisting report JSON makes the UI fast, debuggable, and reproducible

### 6. Copilot

**Tables:** `copilot_conversations`, `copilot_messages`

What is stored:

- one conversation per report
- rolling summary of older chat
- last message included in the summary
- every user/assistant message
- citations, confidence label, needs-more-data flag
- model and token metadata
- sanitized AI error text when fallback was used

Why this design:

- the conversation belongs to a report rather than a global chat domain
- summary persistence keeps prompt size bounded as chats grow
- saving citations and confidence allows the frontend to render explainable responses

### 7. Usage Limits

**Table:** `usage_events`

What is stored:

- action type
- user
- resource references
- provider/model
- metadata payload
- timestamp

Why this design:

- the limit system needs an auditable event log, not just counters
- limits are recomputed from events inside a daily time window
- the same table supports per-user and global daily caps

## Runtime Architecture

### App Startup

`app/main.py` creates the FastAPI app, applies CORS, and logs startup configuration.

`app/db/init_db.py` creates tables on startup and can optionally attach old local portfolios to a demo fallback user when `AUTH_ALLOW_DEMO_FALLBACK=true`.

### API Layer

Routes are grouped under:

- `/api/portfolio`
- `/api/market`
- `/api/portfolio/risk-snapshot`
- `/api/reports`
- `/api/reports/{report_id}/messages`
- `/health`

Route handlers remain relatively thin. Most logic lives in `app/services`.

### Service Layer

The service layer is where the actual application logic sits:

- provider orchestration
- quote/profile/history refresh rules
- report assembly
- copilot prompt building and validation
- usage enforcement
- ownership-aware portfolio loading

This separation was chosen so tests can exercise business logic without going through the entire HTTP stack for every case.

## Feature-by-Feature Design

### Portfolio Workspace

**Primary routes**

- `GET /api/portfolio`
- `POST /api/holdings`
- `PATCH /api/holdings/{holding_id}`
- `DELETE /api/holdings/{holding_id}`

**Key services**

- `portfolio_context.py`
- `portfolio_calculator.py`
- `market_data.py`

**What happens**

1. The backend verifies the Supabase bearer token.
2. A local `User` row is loaded or created.
3. `get_current_user_portfolio()` loads the portfolio or creates a default empty one.
4. Quote/profile context is joined from the market-data tables.
5. `build_portfolio_response()` computes totals, P/L, and weights for the API response.

**Where data is stored**

- holdings in `holdings`
- user portfolio shell in `portfolios`
- latest price/profile context in `market_quotes` and `company_profiles`

**Design decision**

The backend returns a portfolio response that is already enriched with market data and derived metrics. That keeps the frontend simple and avoids duplicating financial calculations in the browser.

### Market Data Refresh

**Primary routes**

- `POST /api/market/refresh`
- `POST /api/market/refresh/{ticker}`

**Key services**

- `market_data.py`
- `providers/alpha_vantage.py`
- `cache.py`
- `rate_limiter.py`

**What happens**

1. The backend checks usage limits and refresh cooldowns.
2. It looks for normalized data in Postgres first.
3. If stale or missing, the provider layer checks Redis for raw-response cache.
4. If Redis misses, Alpha Vantage is called.
5. The normalized result is persisted to Postgres.
6. The raw provider payload can be cached in Redis and/or stored in DB for debugging.

**Where data is stored**

- quotes in `market_quotes`
- profiles in `company_profiles`
- history in `historical_prices`
- short-lived raw cache in Redis

**Why it works this way**

This is intentionally DB-first rather than API-first. Portfolio loading should not hit Alpha Vantage. Refresh operations hydrate shared market data, and normal portfolio views read durable cached state.

### Deterministic Risk Snapshot

**Primary route**

- `GET /api/portfolio/risk-snapshot`

**Key services**

- `risk_metrics.py`
- `risk_scoring.py`
- `risk_config.py`

**What happens**

1. The current user portfolio is loaded.
2. Holdings are paired with saved current quotes and historical prices.
3. The service computes concentration, sector exposure, volatility, drawdown, and recent-return views.
4. Coverage checks determine whether history-based metrics are reliable enough to show.
5. The API returns both metric values and user-facing warnings.

**Where data comes from**

- holdings from `holdings`
- quotes from `market_quotes`
- profiles from `company_profiles`
- price history from `historical_prices`

**Why this is deterministic**

Risk metrics are not generated by AI. They are computed numerically from stored portfolio and price data, which keeps the core risk layer explainable and testable.

### News Fetching And Ranking

**Used by**

- report generation

**Key services**

- `news_fetcher.py`
- `news_ranker.py`

**What happens**

1. For top weighted tickers, the backend looks for fresh cached news in Postgres.
2. If there is not enough fresh coverage, it refreshes via Alpha Vantage.
3. News is deduplicated and stored with per-ticker sentiment rows.
4. The ranker scores articles using holdings context, relevance, sentiment, negative exposure, and recency.
5. The highest-value items are passed into the report context.

**Why this matters**

SignalDesk is portfolio-aware, not ticker-blind. News is not just fetched and shown. It is filtered and ranked based on which holdings matter most to the actual portfolio.

### Report Generation

**Primary routes**

- `POST /api/reports/run`
- `GET /api/reports`
- `GET /api/reports/{report_id}`

**Key services**

- `report_context_builder.py`
- `report_generator.py`
- `report_prompt_builder.py`
- `report_prompts/*`
- `report_validator.py`

**What happens**

1. Usage limits are enforced and recorded.
2. The current portfolio context is loaded.
3. Deterministic metrics and ranked news are assembled into a structured report context.
4. A base report JSON is created.
5. AI stages generate:
   - news impact explanations
   - holding notes
   - executive summary / client briefing / suggested questions
6. Each stage is validated against a structured schema.
7. If validation fails, a repair pass is attempted with a faster model.
8. If AI fails entirely, deterministic fallback analysis is written instead of crashing the pipeline.
9. Optionally, a review pass critiques the generated report.
10. The final saved artifact is written to `reports.report_json`.

**Where data is stored**

- report artifact in `reports`
- source references in `report_sources`
- AI provider/model metadata in `reports`

**Why the report is staged**

The report is broken into stages because different sections have different jobs. Staging keeps prompts smaller, validations narrower, repair easier, and debugging far less painful than a single giant prompt.

### Report Review / Confidence Layer

**Used by**

- report generation when review is enabled

**What happens**

1. The generated AI report is passed into a separate review prompt.
2. The reviewer looks for unsupported claims, missing context, and skeptical points.
3. The review result is saved into `report_json.ai_review`.

**Why it exists**

This is not meant to guarantee correctness. It is meant to make the AI output more inspectable and self-critical, which is especially important for financial analysis UX.

### Copilot

**Primary routes**

- `GET /api/reports/{report_id}/messages`
- `POST /api/reports/{report_id}/messages`

**Key services**

- `copilot_service.py`
- `copilot_prompt_builder.py`
- `copilot_validator.py`
- `copilot_context.py`
- `copilot_summary_service.py`

**What happens**

1. The frontend sends a user message tied to a specific report.
2. The message is stored first, even before an AI answer exists.
3. The backend builds prompt context from:
   - compact saved report context
   - conversation summary
   - recent chat messages
   - current user question
4. The backend chooses either the instant or thinking model.
5. The AI response is validated into a structured response shape.
6. If validation fails, a repair pass is attempted.
7. If the AI call fails, a grounded fallback assistant message is still stored.
8. After a configured message threshold, an asynchronous summary compaction pass updates the conversation summary in DB.

**Where data is stored**

- messages in `copilot_messages`
- conversation summary in `copilot_conversations`

**Why it is report-grounded**

The copilot is designed to answer from the saved report artifact, not from live browsing or ad hoc finance knowledge. That keeps answers consistent with the report the user is actually reading and improves prompt injection resistance.

### Usage Limits And Cooldowns

**Applied to**

- report runs
- copilot messages
- market refreshes

**Key services**

- `usage_limiter.py`

**What happens**

1. Before an expensive action, the backend counts matching events in the current daily window.
2. It checks:
   - per-user daily action limit
   - global AI action limit
   - global expensive-action limit
3. For refreshes, cooldown logic can also be applied.
4. If allowed, a usage event is recorded.
5. If blocked, the API returns a structured `429` payload.

**Why event-based instead of counters**

An event log is easier to audit, easier to extend, and less fragile than trying to maintain distributed counters with partial failure cases.

## Auth And Ownership Model

### How Auth Works

1. The frontend signs the user in through Supabase.
2. The frontend sends `Authorization: Bearer <access_token>` on API calls.
3. The backend verifies the JWT against Supabase JWKS.
4. The verified external identity is mapped to a local `users` row.
5. Portfolio/report/copilot access is always scoped through that local owner.

### Why Local Users Still Exist

Supabase is the identity provider, but the application still needs durable internal relations. Local user rows make it easy to attach portfolios, reports, and usage events without copying Supabase tables into the backend domain model.

## Caching Strategy

### Postgres

Postgres is the durable cache for normalized business data:

- quotes
- profiles
- price history
- news
- reports
- copilot history

### Redis

Redis is the volatile cache for:

- raw provider payload reuse
- provider throttling / coordination

### Why Two Layers

Redis makes provider interactions lighter. Postgres makes the application reproducible and inspectable. Using only Redis would make the app fast but too ephemeral. Using only Postgres would work but would miss easy short-lived cache wins.

## Failure Handling Philosophy

Several backend paths are intentionally designed to degrade rather than crash:

- stale quote fallback if provider refresh fails but cached data exists
- stale news fallback if fresh news is unavailable
- deterministic report fallback if AI generation fails
- fallback copilot assistant message if AI answering fails
- structured warnings when history coverage is too low for volatility/drawdown
- sanitized user-facing failure messages instead of raw provider/internal traces

This matters because the project mixes external dependencies with user-facing workflows. A broken provider should not make the whole product feel broken.

## Testing Strategy

Backend tests currently cover:

- portfolio ownership enforcement
- market data usage behavior
- risk metrics and risk endpoint output
- report generation and failure handling
- copilot flows and validator behavior
- usage limiter behavior

Tests live in `backend/tests/`.

## Design Principles To Remember

If revisiting this code later, these are the highest-level architectural rules the backend currently follows:

1. **DB-first, not provider-first**
   External APIs hydrate durable local state. Normal reads should prefer saved state.

2. **Deterministic core, AI explanation layer on top**
   Risk metrics and report structure come from computed data first. AI explains and synthesizes; it does not replace the core calculations.

3. **Saved report as the main artifact**
   The report is the stable object. The copilot is a layer over that object.

4. **Graceful degradation over brittle failure**
   Cached fallbacks, warnings, and sanitized errors are preferred when possible.

5. **Ownership is enforced on app data, not trusted from the client**
   Supabase proves identity; the backend decides resource access.
