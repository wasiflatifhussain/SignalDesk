# SignalDesk Frontend

Next.js frontend for the SignalDesk portfolio workspace, risk analysis report, and report-grounded copilot.

## Requirements

* Node.js 20+
* npm
* SignalDesk backend running on `http://127.0.0.1:8000`

## First-Time Setup

Run from the project root:

```bash
cd frontend
cp .env.example .env.local
npm install
```

## Start Frontend Server

Use a separate terminal:

```bash
cd frontend
npm run dev
```

Frontend URL:

```text
http://localhost:3000
```

The frontend reads the backend URL from `NEXT_PUBLIC_API_BASE_URL`.

Default value in `frontend/.env.example`:

```text
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```

If the backend is running on `127.0.0.1`, either `localhost` or `127.0.0.1` should work locally.

## Useful Commands

Run lint:

```bash
npm run lint
```

Run production build:

```bash
npm run build
```

Run production server after build:

```bash
npm run start
```

## Phase 1 Portfolio Workspace

The Portfolio page is available at:

```text
http://localhost:3000/portfolio
```

Phase 1 uses manual/mock current prices. Real market prices will be added in Phase 2.

## Phase 2 Market Data

The Portfolio page can refresh Alpha Vantage-backed market data through the backend.

Requirements:

* Backend running on `http://127.0.0.1:8000`
* `ALPHA_VANTAGE_API_KEY` set in `backend/.env`

The add-holding form requires Alpha Vantage to fetch the current market price. If the API key is missing or rate-limited, the holding is not added and the UI shows an error.

## Phase 3 Risk Snapshot

The Portfolio page now renders a responsive deterministic risk snapshot from the backend:

* largest holding concentration
* top 3 concentration
* estimated annualized volatility
* maximum drawdown
* sector exposure
* worst recent holding
* data coverage notes

The section stacks on mobile and keeps the holdings table horizontally scrollable for smaller screens.

## Phase 4 Supabase Auth

The Portfolio page uses Supabase email/password auth.

Set local frontend auth values in `frontend/.env.local`:

```text
NEXT_PUBLIC_SUPABASE_URL=https://your-project-ref.supabase.co
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=sb_publishable_your_key
```

When a user is signed in, API requests include the Supabase access token in the `Authorization`
header so the FastAPI backend can load that user's portfolio.

Frontend auth flow:

```text
User signs in with Supabase email/password
-> Supabase stores the browser session
-> API client asks the auth helper for the current access token
-> API client sends Authorization: Bearer <access_token>
-> backend verifies the JWT and loads that user's portfolio
```

The frontend does not rely on backend cookies for auth. It sends the Supabase JWT explicitly on each
API request.

## Phase 5 Reports

The Portfolio page can run a deterministic risk analysis report. The flow calls:

```text
POST /api/reports/run
```

After creation, the app navigates to:

```text
/reports/{reportId}
```

The report page renders saved structured JSON: report header, top risk drivers, news impact cards,
holding-level notes, data warnings, and a client briefing placeholder for the Phase 6 AI pass.
News cards include deterministic portfolio relevance, sentiment exposure, and news risk scores from
the saved report JSON.
