# SignalDesk Plan

This document tracks delivery status at a high level. Setup, architecture, and operating details live in the project READMEs.

## Phase 1 - Foundation

**Status:** Done

- [x] Established the FastAPI backend and Next.js frontend.
- [x] Added local PostgreSQL and Redis through Docker Compose.
- [x] Added backend configuration, database session setup, and health checks.
- [x] Added initial frontend routes for portfolio and report workflows.
- [x] Verified frontend-to-backend connectivity through the API layer.

## Phase 2 - Portfolio Workspace

**Status:** Done

- [x] Added portfolio and holdings persistence.
- [x] Built holdings create, edit, and delete flows.
- [x] Added portfolio summary calculations for market value, unrealized P/L, and holding weights.
- [x] Added allocation, summary cards, holdings table, loading states, empty states, and errors.
- [x] Kept early manual/mock price support as a fallback while market data was introduced.

## Phase 3 - Market Data Layer

**Status:** Done

- [x] Integrated Alpha Vantage quotes, company profiles, historical prices, and news sentiment.
- [x] Added normalized market tables for quotes, profiles, historical prices, news articles, and ticker-level news metadata.
- [x] Added Redis caching for short-lived provider responses and rate-limit coordination.
- [x] Added provider-aware refresh endpoints for all holdings or an individual ticker.
- [x] Added a provider adapter and registry so market/news logic no longer imports Alpha Vantage directly.
- [x] Added freshness timestamps, stale-data fallback behavior, and user-facing refresh errors.

## Phase 4 - Deterministic Risk Engine

**Status:** Done

- [x] Added concentration metrics for largest holding and top three holdings.
- [x] Added sector exposure from company profile data.
- [x] Added historical portfolio value series construction.
- [x] Added annualized volatility, maximum drawdown, and worst recent holding return.
- [x] Added coverage-aware warnings for sparse or incomplete historical data.
- [x] Added deterministic labels and scoring helpers separate from AI generation.
- [x] Added unit and endpoint tests for risk calculations and sparse-data behavior.

## Phase 5 - Auth And Ownership

**Status:** Done

- [x] Added Supabase JWT verification in the backend.
- [x] Mapped external Supabase identities to local application users.
- [x] Scoped portfolios, reports, copilot messages, and usage events to local users.
- [x] Preserved demo fallback configuration for local development.
- [x] Added ownership tests for portfolio loading and cross-user access denial.

## Phase 6 - Report Pipeline

**Status:** Done

- [x] Added reports and report sources persistence.
- [x] Built report run, report list, and report detail endpoints.
- [x] Built report context assembly from portfolio holdings, risk metrics, market data, and ranked news.
- [x] Added deterministic placeholder report structure before AI integration.
- [x] Added OpenRouter-based structured report generation.
- [x] Added Pydantic validation and repair behavior for model output.
- [x] Added deterministic fallback report content when AI generation fails.
- [x] Added staged synthesis so report sections are generated from compact evidence summaries.
- [x] Added optional confidence review for unsupported claims, skeptical points, missing context, and follow-up questions.
- [x] Rendered report metadata, risk drivers, news impact, holding notes, client briefing, suggested questions, and confidence review in the frontend.

## Phase 7 - Report Copilot

**Status:** Done

- [x] Added report-owned copilot conversations and messages.
- [x] Added message history and send-message endpoints.
- [x] Built compact saved-report context for grounded Q&A.
- [x] Added recent-message loading and rolling conversation summary.
- [x] Added instant and thinking response modes.
- [x] Added structured copilot responses with citations, confidence, and `needs_more_data`.
- [x] Added prompt-injection, live-data, and investment-advice guardrails.
- [x] Built the frontend copilot drawer with message history, citations, suggested questions, errors, and loading states.
- [x] Connected report suggested questions and client-briefing follow-ups to the copilot.

## Phase 8 - Usage Limits And Cost Controls

**Status:** Done

- [x] Added usage event tracking for expensive actions.
- [x] Added per-user daily limits for report runs, copilot messages, and market refreshes.
- [x] Added optional global daily caps for AI actions and expensive actions.
- [x] Added refresh cooldowns to reduce repeated Alpha Vantage calls.
- [x] Returned structured `429` responses for limit failures.
- [x] Added frontend messaging for limit-reached and cooldown states.
- [x] Added tests for usage limiter behavior and market refresh usage.

## Phase 9 - Polish And Demo Readiness

**Status:** Mostly done

- [x] Added clearer empty states for first-run portfolio use.
- [x] Added inline loading, retry, and failure states for portfolio, risk, reports, auth, and copilot flows.
- [x] Improved responsive behavior for portfolio tables, report sections, confidence review, and copilot layout.
- [x] Added finance disclaimers and saved-report metadata.
- [x] Reworked documentation for project overview, setup, architecture, and feature highlights.
- [ ] Add a final demo recording link.
- [ ] Add screenshots or short visual walkthrough assets.
- [ ] Run one full manual demo pass with fresh accounts and clean local data before sharing broadly.

## Remaining Work

- [ ] Add deployment documentation for hosted frontend, backend, database, Redis, Supabase, and required secrets.
- [ ] Add migration workflow documentation if the project moves beyond startup table creation.
- [ ] Add structured JSON logging for production observability.
- [ ] Add broader frontend automated coverage for report and copilot flows.
- [ ] Add a seeded demo data script that can create a predictable showcase portfolio.

## Future Work

- [ ] Move stale market/news refresh work into a scheduled worker or queue-backed background process.
- [ ] Add active ticker tracking so background refreshes prioritize holdings and recent reports.
- [ ] Expand provider support beyond Alpha Vantage through the existing provider registry.
- [ ] Add richer report quality evaluation fixtures for varied portfolio shapes.
- [ ] Add export/share options for generated reports.
- [ ] Add deeper portfolio scenario analysis for hypothetical holding changes.
