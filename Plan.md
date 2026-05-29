# SignalDesk Development Plan

SignalDesk is organized as vertical development slices. Each phase produces a working, testable product increment before the next phase begins.

Build principle:

```text
Reliable data layer -> deterministic risk metrics -> AI report generation -> report-grounded copilot
```

## Phase 0: Project Foundation

**Status:** Complete

### Goal

Set up the application skeleton and local infrastructure.

### Scope

* Create `frontend/` Next.js application.
* Create `backend/` FastAPI application.
* Add `docker-compose.yml` for PostgreSQL and Redis.
* Add environment configuration.
* Add backend health checks.
* Add initial frontend routes.

### Backend Tasks

* Create FastAPI project scaffold.
* Add `/health` endpoint.
* Configure database connection.
* Configure Redis connection.
* Add Alembic migration setup.
* Add base settings/config management.

### Frontend Tasks

* Create Next.js project scaffold.
* Add base layout.
* Add initial routes:
  * `/portfolio`
  * `/reports/[reportId]`
* Add API client setup.
* Verify frontend-to-backend connectivity.

### Success Criteria

* Frontend runs locally.
* Backend runs locally.
* PostgreSQL runs locally.
* Redis runs locally.
* Frontend can call the backend health endpoint.

## Phase 1: Portfolio Workspace With Mock Prices

**Status:** Complete

### Goal

Build the Portfolio Workspace with working portfolio CRUD and calculations before integrating external market data.

### Scope

* Portfolio record.
* Holdings CRUD.
* Mock/manual current prices.
* Portfolio summary cards.
* Allocation chart.
* P/L and holding weight calculations.

### Backend Tasks

* Create `portfolios` table.
* Create `holdings` table.
* Seed one demo portfolio.
* Build holdings CRUD endpoints.
* Build portfolio summary service.
* Calculate market value, unrealized P/L, and holding weights using mock/manual prices.

### Frontend Tasks

* Build Portfolio Workspace layout.
* Build add/edit holding form.
* Build holdings table.
* Build summary cards.
* Build allocation chart.
* Add empty, loading, and error states.

### Success Criteria

* Holdings can be added, edited, and deleted.
* Portfolio value, P/L, and weights are calculated correctly.
* Portfolio page works without external APIs.

## Phase 2: Alpha Vantage Market Data Integration

**Status:** Complete

### Goal

Replace mock/manual prices with real cached market data.

### Scope

* Alpha Vantage provider abstraction.
* Quote refresh.
* Company overview fetch.
* Historical price fetch.
* Redis provider-response caching and shared rate-limit coordination.
* Data freshness timestamps.

### Backend Tasks

* Build `market_data_provider.py` abstraction.
* Build `alpha_vantage_provider.py` implementation.
* Add Alpha Vantage API key configuration.
* Create `market_quotes` table.
* Create `historical_prices` table.
* Create `company_profiles` table.
* Fetch quotes using `GLOBAL_QUOTE`.
* Fetch historical prices using `TIME_SERIES_DAILY`.
* Fetch company profile data using `OVERVIEW`.
* Add Redis caching for raw Alpha Vantage responses.
* Add `/api/market/refresh` endpoint.

### Frontend Tasks

* Add Refresh Market Data button.
* Display real current prices.
* Display company name and sector when available.
* Display last updated timestamps.
* Show friendly API/cache errors.

### Success Criteria

* Common tickers such as AAPL, NVDA, and JPM can fetch quote/profile data.
* Refreshing market data respects cache behavior.
* Normalized market data is stored in PostgreSQL.
* Raw provider responses and rate-limit locks use Redis.
* Portfolio page uses real market data.

## Phase 3: Portfolio Risk Metrics

**Status:** Complete

### Goal

Add deterministic portfolio risk metrics before AI report generation.

### Scope

* Top holding concentration.
* Top 3 holdings concentration.
* Sector exposure.
* 30-day or 90-day annualized volatility.
* 90-day maximum drawdown.
* Worst recent holding return.
* Basic deterministic risk labels.

### Backend Tasks

* Build `risk_metrics.py` as the deterministic risk engine.
* Add `/api/portfolio/risk-snapshot` endpoint.
* Reuse existing portfolio, quote, company profile, and historical price tables.
* Use DB-backed market data first, refreshing historical prices only when stale or missing.
* Calculate top holding concentration.
* Calculate top 3 holdings concentration.
* Calculate sector exposure from company profile data.
* Calculate a historical portfolio value series from current holdings and stored daily close prices.
* Calculate annualized volatility from daily returns.
* Calculate maximum drawdown from the historical portfolio value series.
* Calculate worst recent holding return.
* Return data coverage warnings when history/profile data is incomplete.
* Keep all calculations deterministic and AI-free.

### Backend Testing Tasks

* Add unit tests for daily returns, annualized volatility, maximum drawdown, risk labels, overall labels, and portfolio value series construction.
* Add endpoint tests for `/api/portfolio/risk-snapshot` using an isolated SQLite test database.
* Mock historical refresh calls in endpoint tests so tests do not depend on Alpha Vantage or network access.
* Verify sparse/incomplete historical data produces safe `unavailable` metrics and clear warnings.

### Frontend Tasks

* Add Basic Risk Snapshot section.
* Show concentration metrics.
* Show volatility and drawdown.
* Show sector exposure if available.
* Add data freshness warnings.
* Keep the section responsive on mobile with stacked cards and readable warnings.
* Load risk metrics separately from portfolio CRUD so the page can show portfolio state even if risk data is delayed.

### Success Criteria

* Portfolio page shows risk metrics from real historical data.
* Risk metrics are deterministic and explainable.
* AI is not required for this phase.

## Phase 4: User Accounts And Portfolio Ownership

**Status:** Complete

### Goal

Move from one shared demo portfolio to user-owned portfolios before report/report-copilot data is built on top of it.

### Scope

* User identity model.
* Portfolio ownership.
* Current-user backend dependency.
* User-scoped holdings and risk reads.
* Demo/guest portfolio fallback for interviews.
* Auth-provider-ready seams without needing full production auth UI immediately.

### Backend Tasks

* Add an application user table for local ownership.
* Add `user_id`/owner relationship to portfolios.
* Seed a demo user and demo portfolio.
* Build a `get_current_user` dependency that returns the demo user for now.
* Replace `get_demo_portfolio` usage in portfolio/risk API routes with current-user portfolio loading.
* Add authorization helpers so subsequent report/copilot routes can enforce owner access consistently.
* Keep market data tables global/shared across users.
* Add tests for user-owned portfolio loading and cross-user access denial.

### Frontend Tasks

* Retain the demo-user flow during early development.
* Prepare API client and UI copy for user-owned portfolio state.
* Add first-run empty-state copy for accounts without an existing portfolio.
* Defer full sign in/sign out UI until a real auth provider is selected.

### Success Criteria

* Portfolio and risk endpoints operate through a current-user ownership path.
* The shared demo portfolio is no longer hardcoded as the product path.
* Reports can be added next with user ownership from day one.
* Market data remains shared and cached globally.

## Phase 5A: Report Data Pipeline Without AI

**Status:** Complete

### Goal

Build the report structure and data pipeline before OpenRouter integration.

### Scope

* Reports table.
* Report creation endpoint.
* Report JSON schema.
* Source records.
* Alpha Vantage news fetcher.
* News ranking service.
* Risk scoring service.
* Deterministic placeholder report JSON.

### Backend Tasks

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

### Frontend Tasks

* Build Report page layout.
* Render report header.
* Render top risk drivers.
* Render news impact cards.
* Render holding-level notes section.
* Render client briefing placeholder.
* Add loading and error states.

### Success Criteria

* Run Portfolio Risk Analysis creates a report record.
* Report page renders structured report sections.
* News appears with relevance, sentiment, and holding weight.
* Report page works before AI generation is added.

## Phase 5B: Provider Adapter Cleanup

**Status:** Complete

### Goal

Decouple report, market-data, and news services from direct Alpha Vantage imports before AI report generation.

### Scope

* Generic provider interface.
* Generic provider error.
* Alpha Vantage adapter implementation.
* Provider registry selected by configuration.
* No additional market/news providers yet.

### Backend Tasks

* Add provider types under `services/providers`.
* Wrap Alpha Vantage with an adapter exposing normalized quote, profile, history, and news methods.
* Add `MARKET_DATA_PROVIDER=alpha_vantage`.
* Update market data refresh logic to use the provider registry.
* Update news fetch/cache logic to use the provider registry.
* Keep normalized PostgreSQL tables provider-aware through their `provider` columns.

### Success Criteria

* Existing Alpha Vantage behavior is unchanged.
* Services no longer import Alpha Vantage directly except inside the adapter layer.
* Future Polygon/Finnhub provider work can plug into the registry without changing report generation.

## Phase 6A: Structured AI Report Generation

**Status:** Complete

### Goal

Replace placeholder report content with one OpenRouter-generated structured analysis pass.

### Scope

* OpenRouter client.
* Single structured report generation prompt.
* Use saved Phase 5A sentiment, relevance, holding weight, sentiment exposure, and news risk scores as evidence.
* Pydantic output validation.
* Retry/repair on invalid JSON.
* Safe fallback when AI generation fails.
* Configurable OpenRouter models and generation settings.

### Model Plan

* Primary report model: Qwen Plus-class model through OpenRouter.
* Repair model: Qwen Flash-class model through OpenRouter.
* Keep model names configurable with environment variables so Qwen, DeepSeek, Gemini, or another OpenRouter model can be swapped without code changes.

### AI-Generated Sections

* Executive summary.
* Risk driver explanations grounded in deterministic risk drivers and sentiment-aware news evidence.
* News impact explanations using ticker sentiment, relevance, holding weight, sentiment exposure, and source links.
* Holding-level analyst notes.
* Client briefing.
* Suggested questions.

### Backend Tasks

* Build `openrouter_client.py`.
* Build `report_generator.py`.
* Build `report_validator.py`.
* Build `report_prompt_builder.py` or equivalent prompt construction helper.
* Create structured report generation prompt that treats saved report JSON as the source of truth.
* Harden the structured prompt so executive summary, risk explanations, client briefing, and holding notes explicitly use available news/sentiment evidence where relevant.
* Require executive summary to mention both one portfolio/risk metric and one news/sentiment theme when news exists.
* Require client briefing to synthesize financial/risk context, news/sentiment context, and monitoring priorities without repeating earlier sections.
* Require risk explanations to reference news only when it reinforces the specific risk driver.
* Include Phase 5A sentiment fields in the prompt: ticker sentiment score/label, relevance score, holding weight, sentiment exposure, negative sentiment exposure, and news risk score.
* Validate AI response with Pydantic.
* Retry once with a repair prompt if output is invalid.
* Store AI-generated analysis under `report_json.ai_analysis` in PostgreSQL while preserving deterministic Phase 5A evidence.
* Store AI provider/model metadata.
* Add safe deterministic fallback when the OpenRouter call fails.

### Frontend Tasks

* Render AI executive summary.
* Render AI risk explanations.
* Render AI news impact explanations.
* Render AI holding notes.
* Render client briefing.
* Render suggested questions.
* Show model/provider metadata.
* Show finance disclaimer.

### Success Criteria

* Report is generated as structured JSON.
* UI renders all AI-generated report sections.
* Report is portfolio-aware and evidence-backed.
* AI explanations explicitly connect news sentiment to portfolio exposure when sentiment evidence is available.
* AI output avoids unsupported claims and direct investment advice.

## Phase 6B: Staged Report Synthesis Upgrade

**Status:** Complete

### Goal

Improve report quality by adding a staged synthesis step before report narrative generation.

### Scope

* Evidence synthesis pass.
* Final report generation pass.
* Pydantic validation and repair.
* Same `ai_analysis` output schema as Phase 6A.

### Pipeline

```text
deterministic evidence
-> evidence synthesis pass
-> final report generation pass
-> Pydantic validation and repair
```

The synthesis pass produces compact intermediate JSON such as:

* portfolio-level implications
* news/sentiment themes with supporting `news_id` values
* holding-level synthesis using financial stats and related news IDs
* data limitations and monitoring priorities

The final report prompt uses deterministic evidence plus the synthesis JSON to generate the
same `ai_analysis` schema. This improves output quality without moving directly to many independent prompts.

### Backend Tasks

* Build staged report prompt helpers.
* Generate compact intermediate synthesis JSON from deterministic evidence.
* Feed synthesis output into the final report generation pass.
* Validate final output against the existing `ai_analysis` schema.
* Preserve deterministic report context and AI metadata.

### Success Criteria

* Final reports remain schema-compatible with Phase 6A.
* Report sections are less generic and better grounded in the available evidence.
* Existing report UI continues to render without structural changes.
* Fallback and repair behavior remain intact.

## Phase 6C: Report Confidence Audit

**Status:** Complete

### Goal

Add a non-mutating report confidence/audit pass after the staged report is generated.

### Scope

* Optional DeepSeek review pass after Phase 6B generation.
* Reviewer prompt that checks unsupported claims, missing evidence, weak risk wording, advice-like language, and overstatement of small holdings.
* Store confidence score, strengths, skeptical points, unsupported/weak claims, missing context, and follow-up questions under `report_json.ai_review`.
* Preserve the original `report_json.ai_analysis`; this phase does not rewrite the report.
* Store review metadata for transparency and debugging under `report_json.ai_metadata.review`.

### Recommended Model Roles

* Generator: Qwen Plus-class model for structured report writing and evidence-grounded synthesis.
* Reviewer: DeepSeek reasoning model for critique, evidence checks, and missing-risk detection.
* Repair: Qwen Flash-class model for JSON repair only.

### Backend Tasks

* Add `OPENROUTER_USE_REVIEW_PASS`.
* Add `OPENROUTER_REVIEW_MODEL` and `OPENROUTER_REVIEW_MAX_TOKENS`.
* Build review prompt that compares `ai_analysis` against deterministic Phase 5A evidence.
* Validate review output with a dedicated Pydantic schema.
* Store review findings under `report_json.ai_review`.
* Store review model/status metadata under `report_json.ai_metadata.review`.
* Continue returning the normal Phase 6B report if the review pass fails.

### Success Criteria

* Confidence audit can be enabled or disabled by config.
* Review pass catches unsupported claims or missing evidence without blocking report generation or rewriting the report.
* UI can show report confidence and skeptical points separately from the report narrative.
* Latency/cost tradeoff is explicit and optional.

## Phase 6D: AI Report Quality Evaluation

**Status:** Complete

### Goal

Validate report quality across varied portfolio shapes before building the report copilot on top of
the generated report JSON.

### Scope

* Manual and/or scripted test portfolios.
* Different concentration, diversification, sector, P/L, volatility, drawdown, and news-coverage cases.
* Compare AI output against deterministic evidence.
* Track prompt/model failures and quality regressions.

### Test Portfolio Combos

* Highly concentrated single-name portfolio.
* Balanced diversified portfolio.
* Portfolio with one large loser and several small winners.
* Portfolio with one large winner and several weak holdings.
* Portfolio with limited historical price coverage.
* Portfolio with no/limited news coverage.
* Portfolio with mixed bullish/bearish news across top holdings.
* Portfolio with stale market/news data fallback.

### Evaluation Checklist

* Executive summary reflects the whole report, not only the largest ticker.
* Client briefing adds monitoring context without inventing facts.
* Risk explanations align with deterministic labels and values.
* News impact explanations preserve source URLs and do not summarize beyond provider summaries.
* Holding notes use financial stats and only related `news_id` evidence.
* AI does not give buy/sell/hold advice.
* Fallback behavior is clear when AI, market data, or news data fails.

### Success Criteria

* Reports remain schema-valid across test portfolios.
* AI output stays grounded in deterministic evidence.
* Known weak cases are documented before Phase 7 starts.

## Phase 7: Report Copilot

**Status:** Complete

### Goal

Add follow-up Q&A grounded in the generated report.

### Scope

* `copilot_messages` table.
* `copilot_conversations` table.
* Compact report serializer.
* Recent message loader.
* Rolling conversation summary.
* Copilot prompt.
* Structured response with citations.
* Frontend copilot drawer.
* Instant and thinking answer modes.
* Prompt-injection, live-data, and investment-advice guardrails.

### Phase 7 Rounds

#### 7A: Backend Foundation

**Status:** Complete

* Add `copilot_conversations` and `copilot_messages`.
* Add report-owned access checks for copilot routes.
* Add `GET /api/reports/{report_id}/messages`.
* Add `POST /api/reports/{report_id}/messages`.
* Store and return messages before adding advanced memory.

#### 7B: Grounded Answer Service

**Status:** Complete

* Build compact report context serializer.
* Build recent message loader using the last-6-message rule.
* Build copilot prompt builder.
* Build structured copilot response schema with citations, confidence, and `needs_more_data`.
* Build copilot answer service using OpenRouter through the backend.
* Validate AI output and fallback safely on invalid responses.
* Keep saved report JSON as the source of truth when user prompts conflict with report facts.

#### 7C: Frontend Chat Panel

**Status:** Complete

* Add Report Copilot drawer inside the report page.
* Use a right-side drawer on desktop and a mobile-friendly overlay on small screens.
* Render user and assistant bubbles, citations, loading, and error states.
* Persist chat after refresh through the message API.
* Support Enter to send and Shift+Enter for multiline input.
* Render AI response formatting cleanly instead of showing raw Markdown markers.

#### 7D: Suggested Questions Integration

**Status:** Complete

* Render suggested question chips from saved report JSON.
* Clicking a suggested question submits it as a normal copilot message.
* Keep suggested questions report-grounded and answerable from the report context.
* Make Client-Ready Briefing follow-up questions clickable and route them into Copilot.
* Avoid duplicate sends when a briefing question opens the drawer and submits.

#### 7E: Memory And Long Chat Handling

**Status:** Complete

* Add rolling conversation summary for older messages.
* Summarize older messages when conversation length exceeds the MVP threshold.
* Send compact report context, rolling summary, and recent messages.
* Treat summary as continuity only; report JSON remains source of truth.
* Run summarization as a background task after the initial response is stored.
* Store summary progress with `last_summarized_message_id` and skip stale summary writes.

#### 7F: Guardrails And Cost Controls

**Status:** Complete

* Prevent generic finance assistant behavior.
* Refuse live-market claims and prompt for a fresh report when newer data is required.
* Avoid buy/sell/hold advice and unsupported facts.
* Count copilot questions as expensive demo actions.
* Enforce limits and graceful errors.
* Treat hypothetical portfolio changes as qualitative only unless a new report is generated.
* Preserve friendly failure UX when OpenRouter configuration/model calls fail.

### Backend Tasks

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
* Add mode-specific models for instant and thinking responses.
* Add background conversation summarization after threshold.

### Frontend Tasks

* Build Report Copilot drawer.
* Render suggested question chips.
* Render message list.
* Render user/assistant bubbles.
* Render citations below assistant messages.
* Add loading state.
* Add error state.
* Persist chat on refresh.
* Add compact instant/thinking toggle.
* Add clickable Client-Ready Briefing follow-up questions.
* Coordinate Copilot and confidence overlays so only one is open at a time.

### Success Criteria

* Suggested questions appear from the report JSON.
* Follow-up questions can be submitted.
* Copilot answers using report context.
* Copilot avoids generic finance advice.
* Messages persist after refresh.
* Long chats summarize older context instead of sending the full history.
* Live-data, advice, and prompt-injection attempts stay grounded in the saved report.
* OpenRouter failures show a friendly recoverable error instead of freezing the UI.

## Phase 8: Per-User Demo Usage Limits And Cost Controls

**Status:** Complete

### Goal

Protect paid APIs and AI credits before sharing the demo while keeping limits fair across users.

### Scope

* Usage events table.
* Per-user daily limits for expensive actions.
* Optional global daily safety caps.
* Friendly limit-reached UI.
* Manual refresh cooldowns.
* Quota-aware provider request budgeting.

### Phase 8 Rounds

#### 8A: Usage Event Tracking

**Status:** Complete

* Add a `usage_events` table/model.
* Log expensive actions with user, action type, resource type/id, provider/model when relevant, timestamp, and metadata.
* Treat PostgreSQL as the source of truth for demo-scale auditing and debugging.

#### 8B: Per-User Daily Limits

**Status:** Complete

* Build `usage_limiter.py`.
* Add configurable per-user daily limits.
* Use daily windows first because they are easy to explain, test, and map to provider/API budgets.
* Suggested defaults:
  * `USAGE_LIMIT_REPORT_RUNS_PER_USER_PER_DAY=5`
  * `USAGE_LIMIT_COPILOT_MESSAGES_PER_USER_PER_DAY=30`
  * `USAGE_LIMIT_MARKET_REFRESHES_PER_USER_PER_DAY=10`

#### 8C: Global Safety Caps

**Status:** Complete

* Add optional global daily caps as an emergency brake.
* Suggested defaults:
  * `USAGE_LIMIT_GLOBAL_AI_ACTIONS_PER_DAY=100`
  * `USAGE_LIMIT_GLOBAL_EXPENSIVE_ACTIONS_PER_DAY=200`
* Keep per-user limits as the primary product behavior.

#### 8D: Backend Enforcement

**Status:** Complete

* Enforce limits on report generation.
* Enforce limits on copilot questions.
* Enforce limits/cooldowns on manual market or news refreshes.
* Return friendly structured `429` responses when limits are reached.

#### 8E: Frontend Limit UX

**Status:** Complete

* Show clear daily-limit messages for reports, copilot, and refreshes.
* Disable or soften expensive action buttons when a known limit is reached.
* Avoid exposing raw provider/backend error text in the UI.

#### 8F: Provider Cooldowns

**Status:** Complete

* Prevent repeated manual refresh clicks from burning Alpha Vantage quota.
* Reuse stored/cached data when it is still fresh.
* Show recent-refresh messaging instead of firing duplicate provider calls.

### Expensive Actions

Count:

* running a report
* asking a copilot question
* force-refreshing market/news data

Do not count:

* loading portfolio page
* loading report page
* normal read-only API requests

### Backend Tasks

* Create `usage_events` table.
* Build `usage_limiter.py`.
* Log usage events to PostgreSQL.
* Add per-user daily limit configuration.
* Add optional global daily safety-cap configuration.
* Enforce limits on report generation.
* Enforce limits on copilot questions.
* Enforce market/news refresh limits and cooldowns.
* Return structured limit errors with action type, limit, remaining count, and reset time when possible.

### Frontend Tasks

* Show friendly limit-reached messages.
* Disable or soften expensive action buttons when a known limit is reached.
* Surface remaining daily actions/reset time if the backend provides it.
* Keep report, copilot, and refresh limit messaging specific to the action the user attempted.

### Success Criteria

* API/AI usage is budget-controlled per user.
* Global safety caps protect project-level API credits.
* Limit errors are clear and friendly.
* Demo can be shared safely.
* User-triggered refreshes avoid burst behavior through per-user limits and cooldowns.

## Phase 9: Polish And Demo Readiness

### Goal

Prepare the project for portfolio/CV use and live demonstration.

### Scope

* Better empty states.
* Seeded demo portfolio.
* Loading skeletons.
* Error states.
* Mobile layout.
* Data disclaimer.
* Finance disclaimer.
* README architecture section.
* Demo script.
* Screenshots.

### Backend Tasks

* Add robust error handling.
* Add seed script for demo portfolio.
* Add logging.
* Add tests for core calculations.
* Add tests for risk scoring.
* Add tests for report schema validation.

### Frontend Tasks

* Improve visual hierarchy.
* Add responsive layout.
* Add loading skeletons.
* Add empty states.
* Add error states.
* Add demo-friendly copy.

### Documentation Tasks

* Update README with architecture.
* Add setup instructions.
* Add API/provider notes.
* Add AI workflow explanation.
* Add project demo story for interviews.

### Success Criteria

* Demo path is clear.
* Application polish supports portfolio/CV presentation.
* README explains the finance and AI engineering architecture.
* Architecture and tradeoffs are clearly documented for review and demonstration.

## Future Planning

### Background Market Data Refresh

#### Goal

Move stale market-data refresh work out of user-triggered requests when the app is prepared for production deployment.

#### Scope

* Active ticker tracking from user-owned portfolios and recent reports.
* Gradual stale quote, profile, history, and news refreshes outside request/response flows.
* Provider quota budgeting.
* Jittered refresh windows to reduce cache stampedes.
* Scheduler or worker execution model.

#### Implementation Notes

* Manual refresh limits and cooldowns are sufficient for the local demo.
* A future implementation can use a scheduled worker, cron job, managed background task, or queue-backed worker.
* Refresh jobs prioritize active tickers, respect provider quotas, and avoid refreshing every stale ticker during a single user action.
* Usage events and provider metadata added in Phase 8 provide the foundation for future budgeting and observability.


Phase 9 should be the “make this demo feel finished” phase. Since the core product works now, I’d split it into practical polish rounds:

9A: Demo Data And Reset Flow
Seed a clean demo portfolio/report state that always looks good in a walkthrough. Add or document a reset command so the app can be restored before demos.

9B: Empty, Loading, And Error States
Review Portfolio, Reports, Report Detail, Copilot, auth states, usage-limit states, and market-refresh states. Make sure none of them look broken, raw, or too technical.

9C: Mobile And Responsive Pass
Do a final pass on navbar, portfolio table, risk cards, report sections, confidence modal, copilot drawer, and action buttons on phone widths.

9D: README And Architecture Docs
Update setup, env vars, local Postgres/Supabase auth explanation, AI providers, rate limits, report pipeline, copilot memory, and demo commands. This is important for portfolio/CV review.

9E: Test And Build Hardening
Run full backend tests, frontend build, lint/format checks if available, and fix any warnings or brittle tests. Also verify env examples match the actual required settings.

9F: Demo Script And Screenshots
Write a short demo path: sign in, add/refresh holdings, run report, inspect confidence, ask copilot, hit usage-limit behavior. Add screenshots or notes for README/portfolio submission.

9G: Final Production Readiness Review
Check for secret leakage, debug logs, raw tracebacks, fragile env defaults, stale TODOs, user-facing wording, and whether local vs production deployment assumptions are clearly documented.