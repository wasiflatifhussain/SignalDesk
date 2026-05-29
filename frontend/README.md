# SignalDesk Frontend

The frontend is a Next.js application for authentication, portfolio management, risk snapshot viewing, report review, and the report-grounded copilot experience.

This README focuses on how the frontend is structured, how it talks to the backend, what each feature does, and why the UI is organized the way it is.

## Tech Stack

- **Next.js** for the application shell and routing
- **React** for client-side UI state
- **TypeScript** for typed API contracts and component safety
- **Tailwind CSS** for UI styling and responsive layout
- **Supabase JS** for browser authentication
- **Sonner** for toast notifications

## Why This Stack Was Chosen

### Next.js

Next.js provides a simple app router structure, production build tooling, and a clean home for a mostly client-driven product UI.

### React + TypeScript

The UI depends on several asynchronous states: auth, market refresh, report generation, copilot messages, usage limit responses, and modal/drawer interactions. React handles this well, and TypeScript helps keep backend response shapes explicit.

### Tailwind CSS

The project UI is a dense product interface rather than a marketing site. Tailwind makes it easier to iterate on spacing, responsive behavior, drawer/modal layouts, and state styling without building a large custom CSS system.

### Supabase JS

The frontend owns the sign-in session and explicitly sends the access token to the backend. This keeps the auth story simple and avoids coupling the FastAPI backend to browser-cookie session state.

## Local Setup

### Requirements

- Node.js 20+
- npm
- Backend running on `http://127.0.0.1:8000`
- Supabase project credentials for browser auth

### First-Time Setup

Run from the project root:

```bash
cd frontend
cp .env.example .env.local
npm install
```

### Environment Variables

Frontend variables live in `frontend/.env.local`.

```text
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
NEXT_PUBLIC_SUPABASE_URL=https://your-project-ref.supabase.co
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=sb_publishable_your_key
```

### Start The Frontend

```bash
cd frontend
npm run dev
```

Frontend URL:

```text
http://localhost:3000
```

## Useful Commands

Run lint:

```bash
npm run lint
```

Run production build:

```bash
npm run build
```

Run production server:

```bash
npm run start
```

## Frontend Structure

```text
frontend/src/app/          Route entry points and page layout
frontend/src/components/   UI components by domain
frontend/src/lib/          API client, auth helpers, Supabase client, local helpers
frontend/src/app/globals.css
```

Current key files:

- `src/app/page.tsx` - landing / home state
- `src/app/portfolio/page.tsx` - portfolio workspace page
- `src/app/reports/page.tsx` - reports list
- `src/app/reports/[reportId]/page.tsx` - report detail page
- `src/components/portfolio/portfolio-workspace.tsx` - main portfolio workflow UI
- `src/components/reports/report-copilot-panel.tsx` - copilot chat UI
- `src/components/auth/*` - auth provider, auth gate, auth form, auth status
- `src/lib/api.ts` - typed backend API layer

## Frontend Architecture

### 1. Browser Auth Lives In The Frontend

The frontend signs users in directly with Supabase and stores the browser session client-side.

How it works:

1. `supabase.ts` creates the browser client from public env vars.
2. `auth-provider.tsx` reads and tracks the Supabase session.
3. `auth-form.tsx` handles sign-in and sign-up.
4. `getAccessToken()` returns the current bearer token.
5. `api.ts` attaches `Authorization: Bearer <token>` on backend requests.

Why this design was used:

- keeps auth responsibility where the browser session exists
- avoids backend cookie/session complexity
- makes the FastAPI backend a clean token-verified API

### 2. API State Is Mostly Component-Scoped

The frontend does not currently use React Query or a global API cache layer. Most state is handled close to the relevant screen:

- portfolio state inside `PortfolioWorkspace`
- report detail state inside the report page
- copilot message state inside `ReportCopilotPanel`

Why this design was used:

- the app currently has a small number of routes
- data dependencies are fairly direct
- local state kept the implementation simpler during iterative development

Trade-off:

- this is easier to reason about now, but if the app grows substantially, a query/cache layer may become worth introducing

### 3. Typed API Contracts Live In `src/lib/api.ts`

`api.ts` contains:

- response/request types
- fetch wrappers
- auth-aware request helper
- normalized API error handling

Why this design was used:

- keeps backend shapes centralized
- avoids copy-pasting fetch logic in components
- makes component code read closer to product logic than transport logic

## Feature-By-Feature Breakdown

### Portfolio Workspace

**Main file:** `src/components/portfolio/portfolio-workspace.tsx`

What the UI supports:

- load the current user portfolio
- add holdings
- edit holdings
- delete holdings
- add sample/demo holdings
- refresh one ticker or all market data
- run a report
- view allocation, totals, holdings table, and risk snapshot

How it works:

1. On mount, the component loads:
   - `GET /api/portfolio`
   - `GET /api/portfolio/risk-snapshot`
2. It renders summary cards, allocation state, risk cards, and the holdings table.
3. The add/edit/delete flows call the backend and then refresh local portfolio state.
4. Market refresh actions call the backend and then reload portfolio and risk data.
5. Report generation calls `POST /api/reports/run`, then routes to the saved report page.

What the frontend stores:

- in-memory React state for current portfolio, risk snapshot, modals, loading, and errors
- no browser persistence for the portfolio itself

Why the portfolio page is designed this way:

- the backend is the source of truth for valuations and derived metrics
- the frontend should display a consistent saved portfolio view, not maintain independent financial calculations
- the UI is optimized for operational clarity, not spreadsheet-level client editing

### Risk Snapshot

**Rendered inside:** `portfolio-workspace.tsx`

What the UI shows:

- largest holding concentration
- top three concentration
- volatility
- max drawdown
- sector exposure
- worst recent holding
- warnings for incomplete coverage

How it works:

1. The frontend requests `GET /api/portfolio/risk-snapshot`.
2. The returned values are rendered directly, with labels and descriptions from the backend.
3. If loading fails, the page now shows persistent inline error states with retry.

Why this is backend-driven:

- risk metrics should be computed once, consistently, on the server
- this avoids having the frontend reimplement financial logic
- keeping labels/descriptions server-side helps maintain a single interpretation layer

### Reports List

**Main file:** `src/app/reports/page.tsx`

What it does:

- loads saved reports for the signed-in user
- shows status, timestamps, portfolio value, and high-level report metadata
- links into a full report detail page

What the frontend stores:

- in-memory route-level state for the list, loading, and error conditions

Why it exists:

- reports are saved artifacts and should be browsable independently of the portfolio page
- this allows portfolio analysis history to remain visible after multiple runs

### Report Detail Page

**Main file:** `src/app/reports/[reportId]/page.tsx`

What it renders:

- report header and metadata
- deterministic risk cards
- executive summary
- AI risk explanations
- news impact items
- holding notes
- client-ready briefing
- confidence review modal
- report copilot drawer

How it works:

1. The page fetches `GET /api/reports/{reportId}`.
2. It reads the saved `report_json` artifact rather than recomputing anything.
3. The page renders both deterministic sections and AI-generated sections from the saved JSON.
4. If the report failed or is incomplete, the page shows a clearer failure state instead of pretending the report is simply missing.

What the frontend stores:

- route-local report state
- modal/drawer open state
- queued question state for handing off briefing question clicks to the copilot

Why the report page is artifact-driven:

- reports are meant to be inspectable and stable
- the same saved report should be what the user reads, cites, and asks the copilot about
- avoiding live recomputation keeps the report page reproducible

### Report Confidence Modal

**Rendered from:** report detail page

What it shows:

- confidence score
- strengths
- skeptical points
- unsupported or weak claims
- missing context
- follow-up questions

Why it exists:

- the app treats AI output as reviewable, not unquestionable
- confidence/audit UX gives the user a way to see where the model may be overreaching

### Report Copilot

**Main file:** `src/components/reports/report-copilot-panel.tsx`

What it supports:

- fetch message history
- send freeform questions
- send suggested questions
- instant vs thinking mode
- report-grounded citations
- confidence / needs-more-data labels
- fallback assistant messages when the AI service fails
- conversation drawer on the report page

How it works:

1. The panel loads `GET /api/reports/{reportId}/messages`.
2. Sending a message calls `POST /api/reports/{reportId}/messages`.
3. The UI immediately shows the question and a pending assistant state.
4. The backend returns both the saved user message and assistant message.
5. The panel appends both to local message state.

What the frontend stores:

- loaded message history in local state
- draft text
- pending question state
- current mode
- drawer/card interaction state

Why the copilot is tied to the report page:

- this is not a general site-wide chatbot
- the product value comes from asking questions about a specific saved report
- grounding the experience in the report makes the feature feel more like a research copilot than a generic assistant

### Suggested Questions

Suggested questions appear in two places:

- inside the report content as follow-up prompts
- inside the copilot panel

How it works:

- clicking a suggested question from the report content opens the copilot drawer and queues the question
- the copilot consumes that queued question and sends it once
- deduping logic prevents the old multi-send bug

Why this design was used:

- keeps briefing content interactive
- turns the report into a launch point for deeper exploration
- preserves the feeling that the report and copilot are one connected workflow

### Auth Experience

**Main files**

- `auth-provider.tsx`
- `auth-gate.tsx`
- `auth-form.tsx`
- `auth-status.tsx`

What it does:

- track session state
- show auth form when signed out
- show the product pages when signed in
- let the user sign out from shared navigation

Important behavior:

- sign-out redirects immediately to `/`
- auth form errors now show inline rather than only in toast form

Why auth is wrapped this way:

- `AuthProvider` keeps session state accessible across the app
- `AuthGate` is a simple page-level guard for product routes
- this avoids duplicating auth checks inside every route component

## Routing Model

Current app routes:

- `/` - home / entry page
- `/portfolio` - portfolio workspace
- `/reports` - report history
- `/reports/[reportId]` - saved report detail

The app is intentionally shallow. That keeps the primary workflow linear:

1. sign in
2. manage holdings
3. run report
4. inspect report
5. ask copilot

## Local Storage Usage

The frontend uses local storage sparingly.

Current local helper:

- `latest-report.ts` stores the latest report ID so the UI can remember or react to the most recently generated report

Why this is limited:

- authoritative data should come from the backend
- local storage is used only for lightweight UX state, not core portfolio/report persistence

## Error Handling Philosophy

The frontend tries to distinguish between:

- loading state
- empty state
- failed fetch state
- failed action state
- backend-generated fallback content

Examples:

- portfolio load errors show an inline retry state
- risk snapshot load errors show an inline retry state
- failed report generation does not pretend the report succeeded
- auth errors stay visible inline
- copilot failures still render a saved assistant fallback message

Why this matters:

- the app depends on several external services
- users should be able to tell the difference between “there is no data” and “something failed”

## Responsive / Mobile Design Notes

The frontend is designed to work on mobile as well as desktop.

Important responsive patterns:

- holdings table uses horizontal scroll and sticky columns where useful
- report confidence uses modal/bottom-sheet behavior
- report copilot uses a right drawer on larger screens and a bottom-sheet style layout on mobile
- nested mobile scroll traps were reduced in report sections
- edit/report modals use max-height and internal scrolling on short screens

Why this matters:

- the app is information-dense
- without intentional responsive behavior, risk/report pages become awkward quickly on smaller screens

## Data Flow Summary

### Portfolio Flow

```text
User opens /portfolio
-> frontend requests portfolio + risk snapshot
-> backend returns saved holdings + derived metrics
-> user updates holdings or refreshes data
-> frontend reloads backend state
```

### Report Flow

```text
User clicks run report
-> frontend calls POST /api/reports/run
-> backend generates and stores report artifact
-> frontend routes to /reports/{reportId}
-> report page renders saved JSON
```

### Copilot Flow

```text
User opens report copilot
-> frontend loads saved messages
-> user sends question
-> backend stores user message and generates answer
-> frontend appends saved user + assistant messages
```

## Design Principles To Remember

If revisiting the frontend later, these are the main architectural rules currently in play:

1. **Backend is the source of truth**
   Portfolio values, risk metrics, reports, and copilot history are backend-owned.

2. **The report page renders a saved artifact**
   It should display what was generated, not recompute analysis client-side.

3. **Copilot is report-specific, not global**
   The UI intentionally avoids feeling like a generic floating site chatbot.

4. **State stays close to the feature unless global state is clearly justified**
   This kept the implementation straightforward while the product surface stayed small.

5. **The product UI should explain system state clearly**
   Loading, empty, success, limit-reached, and fallback states should all feel distinct.
