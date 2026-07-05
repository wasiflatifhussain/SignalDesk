# SignalDesk

SignalDesk is a portfolio research and risk analysis application that combines portfolio management, deterministic risk metrics, AI-generated risk reports, and a report-grounded copilot.

The product is built around one rule: financial AI should stay tied to actual holdings, computed risk metrics, saved market data, and sourced evidence instead of acting like a generic finance chatbot.

## Demo

A demo recording walkthrough will be linked here once available: [`Link`](https://youtu.be/sTULX7GNjcI?si=-zjvcJ6tD5vDOvjy)

## What SignalDesk Does

- Manages user-owned portfolios with holdings, average cost, refreshed prices, company metadata, allocation, market value, and unrealized P/L.
- Calculates deterministic portfolio risk metrics such as concentration, sector exposure, volatility, maximum drawdown, and worst recent holding return.
- Fetches and caches market data, company profiles, historical prices, and news sentiment through a provider abstraction.
- Ranks news by portfolio relevance using holding weight, ticker relevance, sentiment, exposure, and recency.
- Generates saved AI risk reports from deterministic portfolio evidence, ranked news, and validated structured model output.
- Adds an optional confidence review pass that flags unsupported claims, missing context, and skeptical points.
- Provides a report-grounded copilot for follow-up questions tied to a saved report artifact.
- Enforces per-user usage limits and cooldowns for report generation, copilot messages, and manual market refreshes.

## AI Engineering And Prompting Highlights

- Uses structured OpenRouter model calls for portfolio risk report generation, with Pydantic validation and repair paths for invalid model output.
- Designs multi-stage prompts for evidence synthesis, news impact, holding notes, final report writing, confidence review, and report-grounded copilot answers.
- Runs staged synthesis before final report writing so the model reasons over compact evidence instead of an unstructured prompt payload.
- Separates model roles across generation, repair, review, instant copilot responses, thinking copilot responses, and conversation summarization.
- Adds an optional AI confidence review pass that critiques unsupported claims, missing context, overstatement, and weak risk wording without rewriting the original report.
- Grounds the copilot in saved report artifacts, citations, rolling conversation memory, and recent messages rather than live browsing or generic finance chat.
- Uses schema-first prompting so free-form model output becomes typed application data before the UI or downstream services consume it.
- Keeps financial calculations deterministic while using AI for explanation, synthesis, review, and report-specific Q&A.
- Applies guardrails for prompt injection, live-market claims, unsupported advice, and buy/sell/hold recommendations.

## Architecture

```text
Next.js frontend
  -> Supabase browser auth
  -> FastAPI backend
    -> Portfolio, market data, risk, reports, copilot, usage APIs
      -> Deterministic portfolio and risk services
      -> Provider adapter for Alpha Vantage market/news data
      -> OpenRouter report and copilot generation
      -> PostgreSQL durable application state
      -> Redis provider cache and rate-limit coordination
```

The deterministic layer owns portfolio values, exposure, risk metrics, data coverage, ownership, and usage limits. AI is used for structured synthesis, explanation, review, and report-specific Q&A after the backend has already assembled the evidence.

## Tech Stack

| Area | Tools |
| --- | --- |
| Frontend | Next.js, React, TypeScript, Tailwind CSS, Supabase JS |
| Backend | FastAPI, Python 3.12+, SQLAlchemy, Pydantic |
| Database | PostgreSQL |
| Cache | Redis |
| Auth | Supabase Auth |
| Market Data | Alpha Vantage through a provider adapter |
| AI | OpenRouter |
| Tests | Pytest, ESLint, Next.js build |

## Repository Layout

```text
.
|-- backend/              # FastAPI APIs, services, models, schemas, tests
|-- frontend/             # Next.js product UI
|-- FEATURES.md           # Product, architecture, AI, and reliability highlights
|-- Plan.md               # Delivery status checklist and remaining work
|-- docker-compose.yml    # Local PostgreSQL and Redis
`-- README.md             # Project overview
```

## Setup

Start with the backend because PostgreSQL, Redis, market data, auth verification, reports, and copilot flows are coordinated there.

- Backend setup: [backend/README.md](backend/README.md)
- Frontend setup: [frontend/README.md](frontend/README.md)
- Technical highlights: [FEATURES.md](FEATURES.md)
- Delivery status: [Plan.md](Plan.md)

## Local Development Flow

1. Start PostgreSQL and Redis from the project root.
2. Configure backend environment variables for database, Redis, Supabase, Alpha Vantage, and OpenRouter.
3. Start the FastAPI backend on `http://127.0.0.1:8000`.
4. Configure frontend environment variables for the backend URL and Supabase browser client.
5. Start the Next.js frontend on `http://localhost:3000`.
6. Sign in through Supabase.
7. Add holdings, refresh market data, inspect risk metrics, run a report, and ask report-specific copilot questions.

## Evaluation And Testing

Backend tests cover portfolio ownership, usage limits, market refresh behavior, risk calculations, report generation, copilot flows, and validators.

```bash
source .venv/bin/activate
pytest backend
```

Frontend checks use ESLint and the production build.

```bash
cd frontend
npm run lint
npm run build
```
