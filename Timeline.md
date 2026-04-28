# SignalDesk Development Timeline

SignalDesk will be developed in vertical slices. Each phase should produce a working, testable part of the product before moving to the next phase.

Build principle:

```text
Reliable data layer -> deterministic risk metrics -> AI report generation -> report-grounded copilot
```

---

# Phase 0: Project Foundation

## Goal

Set up the application skeleton and local infrastructure.

## Scope

* Create `frontend/` Next.js application.
* Create `backend/` FastAPI application.
* Add `docker-compose.yml` for PostgreSQL and Redis.
* Add environment configuration.
* Add backend health checks.
* Add initial frontend routes.

## Backend Tasks

* Create FastAPI project scaffold.
* Add `/health` endpoint.
* Configure database connection.
* Configure Redis connection.
* Add Alembic migration setup.
* Add base settings/config management.

## Frontend Tasks

* Create Next.js project scaffold.
* Add base layout.
* Add initial routes:
  * `/portfolio`
  * `/reports/[reportId]`
* Add API client setup.
* Verify frontend-to-backend connectivity.

## Success Criteria

* Frontend runs locally.
* Backend runs locally.
* PostgreSQL runs locally.
* Redis runs locally.
* Frontend can call the backend health endpoint.

---

# Phase 1: Portfolio Workspace With Mock Prices

## Goal

Build the Portfolio Workspace with working portfolio CRUD and calculations before integrating external market data.

## Scope

* Portfolio record.
* Holdings CRUD.
* Mock/manual current prices.
* Portfolio summary cards.
* Allocation chart.
* P/L and holding weight calculations.

## Backend Tasks

* Create `portfolios` table.
* Create `holdings` table.
* Seed one demo portfolio.
* Build holdings CRUD endpoints.
* Build portfolio summary service.
* Calculate market value, unrealized P/L, and holding weights using mock/manual prices.

## Frontend Tasks

* Build Portfolio Workspace layout.
* Build add/edit holding form.
* Build holdings table.
* Build summary cards.
* Build allocation chart.
* Add empty, loading, and error states.

## Success Criteria

* Holdings can be added, edited, and deleted.
* Portfolio value, P/L, and weights are calculated correctly.
* Portfolio page works without external APIs.

---

# Phase 2: Alpha Vantage Market Data Integration

## Goal

Replace mock/manual prices with real cached market data.

## Scope

* Alpha Vantage provider abstraction.
* Quote refresh.
* Company overview fetch.
* Historical price fetch.
* Redis caching.
* Data freshness timestamps.

## Backend Tasks

* Build `market_data_provider.py` abstraction.
* Build `alpha_vantage_provider.py` implementation.
* Add Alpha Vantage API key configuration.
* Create `market_quotes` table.
* Create `historical_prices` table.
* Create `company_profiles` table.
* Fetch quotes using `GLOBAL_QUOTE`.
* Fetch historical prices using `TIME_SERIES_DAILY_ADJUSTED`.
* Fetch company profile data using `OVERVIEW`.
* Add Redis caching for quotes, historical prices, and company profiles.
* Add `/api/market/refresh` endpoint.

## Frontend Tasks

* Add Refresh Market Data button.
* Display real current prices.
* Display company name and sector when available.
* Display last updated timestamps.
* Show friendly API/cache errors.

## Success Criteria

* Common tickers such as AAPL, NVDA, and JPM can fetch quote/profile data.
* Refreshing market data respects cache behavior.
* Market data is stored in PostgreSQL and cached in Redis.
* Portfolio page uses real market data.

---

# Phase 3: Portfolio Risk Metrics

## Goal

Add deterministic portfolio risk metrics before AI report generation.

## Scope

* Top holding concentration.
* Top 3 holdings concentration.
* Sector exposure.
* 30-day or 90-day annualized volatility.
* 90-day maximum drawdown.
* Worst recent holding return.
* Basic deterministic risk labels.

## Backend Tasks

* Build `portfolio_calculator.py`.
* Build `risk_metrics.py`.
* Calculate sector exposure from company profile data.
* Calculate historical portfolio value series from holdings and adjusted close prices.
* Calculate volatility.
* Calculate maximum drawdown.
* Add `/api/portfolio/risk-snapshot` endpoint.

## Frontend Tasks

* Add Basic Risk Snapshot section.
* Show concentration metrics.
* Show volatility and drawdown.
* Show sector exposure if available.
* Add data freshness warnings.

## Success Criteria

* Portfolio page shows risk metrics from real historical data.
* Risk metrics are deterministic and explainable.
* AI is not required for this phase.

---

# Phase 4: Report Data Pipeline Without AI

## Goal

Build the report structure and data pipeline before OpenRouter integration.

## Scope

* Reports table.
* Report creation endpoint.
* Report JSON schema.
* Source records.
* Alpha Vantage news fetcher.
* News ranking service.
* Risk scoring service.
* Deterministic placeholder report JSON.

## Backend Tasks

* Create `reports` table.
* Create `report_sources` table.
* Create report Pydantic schemas.
* Build `/api/reports/run` endpoint.
* Build `/api/reports/{report_id}` endpoint.
* Fetch Alpha Vantage `NEWS_SENTIMENT` data.
* Cache news responses in Redis.
* Build `news_ranker.py`.
* Build `risk_scoring.py`.
* Build `report_context_builder.py`.
* Generate placeholder structured report JSON from deterministic data.

## Frontend Tasks

* Build Report page layout.
* Render report header.
* Render top risk drivers.
* Render news impact cards.
* Render holding-level notes section.
* Render client briefing placeholder.
* Add loading and error states.

## Success Criteria

* Run Portfolio Risk Analysis creates a report record.
* Report page renders structured report sections.
* News appears with relevance, sentiment, and holding weight.
* Report page works before AI generation is added.

---

# Phase 5: AI Report Generation

## Goal

Replace placeholder report content with OpenRouter-generated structured analysis.

## Scope

* OpenRouter client.
* Structured report generation prompt.
* Pydantic output validation.
* Retry/repair on invalid JSON.
* Safe fallback when AI generation fails.

## AI-Generated Sections

* Executive summary.
* Risk driver explanations.
* News impact explanations.
* Holding-level analyst notes.
* Client briefing.
* Suggested questions.

## Backend Tasks

* Build `openrouter_client.py`.
* Build `report_generator.py`.
* Build `report_validator.py`.
* Create structured report generation prompt.
* Validate AI response with Pydantic.
* Retry once with a repair prompt if output is invalid.
* Store AI-generated report JSON in PostgreSQL.
* Store AI provider/model metadata.

## Frontend Tasks

* Render AI executive summary.
* Render AI risk explanations.
* Render AI news impact explanations.
* Render AI holding notes.
* Render client briefing.
* Render suggested questions.
* Show model/provider metadata.
* Show finance disclaimer.

## Success Criteria

* Report is generated as structured JSON.
* UI renders all AI-generated report sections.
* Report is portfolio-aware and evidence-backed.
* AI output avoids unsupported claims and direct investment advice.

---

# Phase 6: Report Copilot

## Goal

Add follow-up Q&A grounded in the generated report.

## Scope

* `copilot_messages` table.
* `copilot_conversations` table.
* Compact report serializer.
* Recent message loader.
* Rolling conversation summary.
* Copilot prompt.
* Structured response with citations.
* Frontend chat panel.

## Backend Tasks

* Create `copilot_messages` table.
* Create `copilot_conversations` table.
* Build compact report context serializer.
* Build recent message loader using last-6-message rule.
* Build rolling conversation summary.
* Build conversation summarizer using OpenRouter.
* Build copilot prompt builder.
* Build structured copilot response schema.
* Build copilot answer service.
* Add `GET /api/reports/{report_id}/messages`.
* Add `POST /api/reports/{report_id}/messages`.
* Store user and assistant messages.
* Store citations with assistant answers.

## Frontend Tasks

* Build Report Copilot panel.
* Render suggested question chips.
* Render message list.
* Render user/assistant bubbles.
* Render citations below assistant messages.
* Add loading state.
* Add error state.
* Persist chat on refresh.

## Success Criteria

* Suggested questions appear from the report JSON.
* Follow-up questions can be submitted.
* Copilot answers using report context.
* Copilot avoids generic finance advice.
* Messages persist after refresh.
* Long chats summarize older context instead of sending the full history.

---

# Phase 7: Demo Usage Limits And Cost Controls

## Goal

Protect paid APIs and AI credits before sharing the demo.

## Scope

* Global 30 expensive-action limit.
* Usage events table.
* Redis usage counter.
* Friendly limit-reached UI.
* Cache TTL enforcement.

## Expensive Actions

Count:

* running a report
* asking a copilot question
* force-refreshing market/news data

Do not count:

* loading portfolio page
* loading report page
* normal read-only API requests

## Backend Tasks

* Create `usage_events` table.
* Build `usage_limiter.py`.
* Store global counter in Redis.
* Log usage events to PostgreSQL.
* Enforce limits on report generation.
* Enforce limits on copilot questions.
* Enforce refresh cooldowns.

## Frontend Tasks

* Show remaining demo actions, optional.
* Show friendly limit-reached message.
* Disable expensive action buttons when limit is reached.

## Success Criteria

* API/AI usage is budget-controlled.
* Limit errors are clear and friendly.
* Demo can be shared safely.

---

# Phase 8: Polish And Demo Readiness

## Goal

Prepare the project for portfolio/CV use and live demonstration.

## Scope

* Better empty states.
* Seeded demo portfolio.
* Loading skeletons.
* Error states.
* Mobile layout.
* Data disclaimer.
* Finance disclaimer.
* README architecture section.
* Demo script.
* Screenshots later.

## Backend Tasks

* Add robust error handling.
* Add seed script for demo portfolio.
* Add logging.
* Add tests for core calculations.
* Add tests for risk scoring.
* Add tests for report schema validation.

## Frontend Tasks

* Improve visual hierarchy.
* Add responsive layout.
* Add loading skeletons.
* Add empty states.
* Add error states.
* Add demo-friendly copy.

## Documentation Tasks

* Update README with architecture.
* Add setup instructions.
* Add API/provider notes.
* Add AI workflow explanation.
* Add project demo story for interviews.

## Success Criteria

* Demo path is clear.
* App is polished enough for portfolio/CV use.
* README explains the finance and AI engineering story.
* Architecture and tradeoffs are easy to explain in interviews.
