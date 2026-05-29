# SignalDesk

SignalDesk is a portfolio research and risk analysis application that combines a portfolio workspace, deterministic risk calculations, AI-generated risk reports, and a report-grounded copilot.

The product is designed around a simple idea: portfolio analysis should stay tied to actual holdings, exposure, risk metrics, and sourced evidence instead of behaving like a generic finance chatbot.

## Project Structure

This repository is split into two main applications:

- `frontend/` - Next.js application for authentication, portfolio management, report viewing, and the report copilot UI
- `backend/` - FastAPI application for portfolio APIs, market data ingestion, risk calculations, report generation, usage limits, and copilot orchestration

Each app has its own setup guide:

- Frontend setup: [frontend/README.md](frontend/README.md)
- Backend setup: [backend/README.md](backend/README.md)

The root `docker-compose.yml` provides local PostgreSQL and Redis for backend development.

## What SignalDesk Does

SignalDesk currently provides four core product areas:

### 1. Portfolio Workspace

- Create and manage a portfolio
- Add, edit, and remove holdings
- Refresh market data for saved positions
- Review current value, unrealized P/L, weights, and company metadata
- Use demo/sample holdings for testing flows locally

### 2. Deterministic Risk Snapshot

- Largest holding concentration
- Top three holdings concentration
- Sector exposure
- Annualized volatility
- Maximum drawdown
- Worst recent holding return
- Coverage-aware warnings when historical data is incomplete

### 3. AI Risk Reports

- Run a structured portfolio risk report from saved holdings and market data
- Combine deterministic metrics, company metadata, ranked news, and AI synthesis
- Render report sections such as executive summary, risk drivers, news impact, holding notes, and client-ready briefing
- Include confidence review and skeptical checks on generated analysis

### 4. Report Copilot

- Ask follow-up questions about a saved report
- Keep answers grounded in the stored report rather than live browsing
- Support report-specific suggested questions and conversation memory
- Enforce guardrails against unsupported advice, prompt injection, and unsupported live-data requests

## High-Level Tech Stack

### Frontend

- Next.js
- React
- TypeScript
- Tailwind CSS
- Supabase browser authentication

### Backend

- FastAPI
- SQLAlchemy
- PostgreSQL
- Redis
- OpenRouter for AI generation
- Alpha Vantage for market data and company information

## External Services And Accounts

Local development does not require paid infrastructure hosting, but several external services are part of the full product flow:

- **Supabase**: required for authentication
- **OpenRouter**: required for AI report generation, report review, and copilot answers
- **Alpha Vantage**: required for quote refresh, company metadata, and historical market data

The backend also expects local **PostgreSQL** and **Redis**, started through the root `docker-compose.yml`.

Setup details, environment variables, and local run commands are documented in:

- [backend/README.md](backend/README.md)
- [frontend/README.md](frontend/README.md)

## Typical Local Flow

1. Start PostgreSQL and Redis from the project root with Docker Compose.
2. Follow the backend setup guide and start the FastAPI server.
3. Follow the frontend setup guide and start the Next.js app.
4. Sign in with Supabase auth.
5. Add holdings or load sample/demo holdings.
6. Refresh market data, inspect the risk snapshot, and run a report.
7. Open the saved report and use the copilot for follow-up questions.

## Where To Look Next

- Product UI and local frontend setup: [frontend/README.md](frontend/README.md)
- API, backend services, and environment setup: [backend/README.md](backend/README.md)

This root README is intentionally high-level. Operational setup, endpoint details, and implementation notes live inside the respective app folders.
