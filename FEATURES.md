# SignalDesk Feature Highlights

This file summarizes the strongest product, architecture, AI, reliability, and frontend decisions in SignalDesk. It is intended as a concise reference for demos, interviews, and future project review.

## Product Capabilities

### Portfolio workspace

SignalDesk provides a user-owned portfolio workspace for adding, editing, and deleting holdings. The page displays portfolio value, unrealized P/L, allocation, holding weights, company metadata, and refreshed market prices.

Portfolio calculations are returned by the backend rather than independently recomputed in the browser. This keeps valuation, weighting, and P/L behavior consistent across the product.

### Market data refresh

Market data refreshes hydrate durable local state rather than powering every page load directly from an external API. Quotes, company profiles, historical prices, and news are normalized into PostgreSQL, while Redis handles short-lived provider response caching and refresh coordination.

Manual refresh actions can target one ticker or all saved holdings. Cooldowns and usage limits protect provider quota during demos.

### Deterministic risk snapshot

The risk snapshot is computed without AI. It includes:

- largest holding concentration
- top three holdings concentration
- sector exposure
- annualized volatility
- maximum drawdown
- worst recent holding return
- data coverage warnings

History-based metrics can become unavailable when coverage is too sparse. This is surfaced explicitly instead of filling the UI with misleading precision.

### AI risk reports

SignalDesk generates saved portfolio reports from holdings, deterministic risk metrics, company metadata, ranked news, and validated AI synthesis. Reports are persisted as structured JSON so they can be reviewed later, rendered consistently, and used as the source of truth for copilot answers.

Report sections include executive summary, risk drivers, news impact, holding notes, client-ready briefing, suggested questions, model metadata, and fallback state when AI generation fails.

### Report copilot

The copilot is attached to a saved report rather than a global chat surface. User questions are answered from the stored report context, rolling conversation summary, and recent messages.

The copilot supports instant and thinking modes, citations, confidence labels, and a `needs_more_data` signal when the saved report cannot support a requested answer.

### Usage limits

Report generation, copilot messages, and manual market refreshes are treated as expensive actions. Usage events are stored in PostgreSQL and used to enforce per-user daily limits, optional global safety caps, and market refresh cooldowns.

This makes the app safer to share as a public or semi-public demo without exposing API credits to unlimited usage.

## Backend Architecture

### DB-first market data

External providers hydrate durable local tables. Normal portfolio and report reads prefer saved state from PostgreSQL, with Redis used for short-lived provider payload reuse and rate-limit coordination.

This makes the app more reproducible, easier to debug, and less dependent on live provider availability during page loads.

### Provider adapter

Market data and news fetches go through a provider registry. Alpha Vantage is the current implementation, but the rest of the application depends on normalized provider methods for quotes, profiles, history, and news.

This keeps future provider expansion isolated from report generation, portfolio calculations, and frontend API contracts.

### Ownership model

Supabase handles identity. The backend verifies Supabase JWTs, maps each external identity to a local `users` row, and scopes portfolios, reports, copilot conversations, and usage events through that local owner.

The backend enforces resource access. Client-provided IDs are not trusted as proof of ownership.

### Saved report artifact

Reports are saved artifacts, not temporary API responses. The `reports` table stores status, model metadata, report JSON, sources, and sanitized failure messages.

This design supports report history, reproducible rendering, confidence review, and report-grounded copilot behavior.

## AI And Prompting Design

### Deterministic evidence before AI

The backend assembles portfolio context, risk metrics, market data, and ranked news before any model call. AI receives structured evidence and writes analysis on top of it.

Risk metrics, ranking features, usage limits, and access control remain deterministic backend behavior.

### Staged report generation

Report generation uses staged prompting. Deterministic evidence is first compacted into synthesis, then the final report sections are generated and validated.

Staging keeps prompts smaller, improves grounding, and makes failures easier to isolate than a single large report prompt.

### Prompt role separation

The AI layer separates generation, repair, review, copilot answering, and conversation summarization into distinct model roles. Each role has a narrower prompt, output schema, and failure path.

This makes the system easier to debug and prevents one prompt from carrying every responsibility in the application.

### Schema validation and repair

AI responses are validated against structured schemas. Invalid JSON or schema-invalid output can be sent through a repair path with a faster model. If the AI path still fails, deterministic fallback content is stored so the report run completes gracefully.

### Evidence-first prompting

Prompts are built from backend-owned evidence: portfolio holdings, calculated risk metrics, market data, ranked news, report metadata, and saved conversation context. The model is asked to synthesize and explain that evidence rather than discover facts independently.

This is especially important in a finance application because the most valuable behavior is traceable reasoning over known inputs, not open-ended market commentary.

### Confidence review

An optional review pass critiques the generated report without rewriting it. The review can flag unsupported claims, missing context, skeptical points, weak wording, and follow-up questions.

The review layer makes AI output more inspectable, especially for finance-facing analysis where overstatement is risky.

### Copilot guardrails

Copilot prompts treat the saved report as the source of truth. The assistant is expected to avoid unsupported live-market claims, prompt-injection attempts, and buy/sell/hold recommendations.

When the report lacks enough information, the response should say so and suggest generating a fresher report rather than inventing live data.

## Reliability And Failure Handling

### Graceful degradation

Several paths are designed to degrade without breaking the entire workflow:

- stale quote fallback when refresh fails
- stale news fallback when fresh news is unavailable
- unavailable risk metrics when historical coverage is too low
- deterministic report fallback when AI generation fails
- saved fallback copilot messages when answer generation fails
- sanitized user-facing errors instead of raw provider traces

### Usage event audit trail

Expensive actions are logged as events rather than maintained only as counters. The event log supports daily limit calculations, global caps, debugging, and future analytics.

### Conversation compaction

Long copilot conversations are compacted into a rolling summary. Recent messages remain available for short-term context, while the saved report stays authoritative for factual grounding.

## Frontend Experience

### Authenticated product shell

The frontend uses Supabase browser auth and sends bearer tokens to the FastAPI backend. Protected product routes are guarded by shared auth components.

### Portfolio workflow

The portfolio page keeps the primary workflow in one place:

- manage holdings
- refresh market data
- inspect allocation and risk
- run a report

Portfolio state is loaded from backend APIs and refreshed after mutations so the UI stays aligned with saved server state.

### Report detail page

The report page renders saved report JSON. It shows deterministic metrics, AI sections, source-aware news impact, holding notes, confidence review, suggested questions, and the copilot entry point.

Rendering the saved artifact keeps the report stable after generation and prevents the page from silently recomputing analysis.

### Report-grounded copilot drawer

The copilot appears as a report-specific drawer. It loads saved message history, submits freeform or suggested questions, renders citations and confidence, and supports instant/thinking mode selection.

The UI reinforces that the chat belongs to the report currently being reviewed.

### Responsive behavior

Dense portfolio and report surfaces include responsive handling for holdings tables, report sections, confidence review, and the copilot drawer. Mobile layouts preserve access to the same workflows without requiring a separate simplified product path.

## Testing And Readiness

### Backend tests

Backend tests cover:

- risk metric calculations
- risk endpoint behavior
- portfolio ownership
- market refresh usage behavior
- report generation and fallback behavior
- copilot service and validator behavior
- usage limiter behavior

```bash
source .venv/bin/activate
pytest backend
```

### Frontend verification

The frontend supports lint and production build checks.

```bash
cd frontend
npm run lint
npm run build
```

### Remaining readiness work

Production readiness would benefit from deployment documentation, structured logging, a seeded demo script, broader frontend automated coverage, and a final demo walkthrough recording.
