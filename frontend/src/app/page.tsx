import Link from "next/link";

import { getHealth } from "@/lib/api";

export default async function Home() {
  const health = await getHealth();

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-6xl flex-col px-4 py-6 sm:px-10 sm:py-8">
      <nav className="flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-center sm:justify-between">
        <Link href="/" className="font-mono text-sm font-semibold uppercase tracking-[0.28em]">
          SignalDesk
        </Link>
        <div className="flex flex-wrap items-center gap-3 text-sm text-muted">
          <Link href="/portfolio" className="rounded-full border border-line px-4 py-2 hover:border-accent">
            Portfolio
          </Link>
          <Link href="/reports/demo" className="rounded-full border border-line px-4 py-2 hover:border-accent">
            Report
          </Link>
        </div>
      </nav>

      <section className="grid flex-1 items-center gap-10 py-10 sm:py-16 lg:grid-cols-[1.1fr_0.9fr]">
        <div>
          <p className="mb-4 font-mono text-xs font-semibold uppercase tracking-[0.3em] text-accent-dark">
            Portfolio Risk Analysis & AI Research Briefings
          </p>
          <h1 className="max-w-4xl text-4xl font-semibold tracking-[-0.06em] sm:text-6xl lg:text-7xl">
            Turn portfolio exposure into an analyst-ready risk briefing.
          </h1>
          <p className="mt-6 max-w-2xl text-lg leading-8 text-muted">
            SignalDesk combines portfolio holdings, market data, risk metrics, news sentiment,
            and AI-generated interpretation into one report-first workflow.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link
              href="/portfolio"
              className="rounded-full bg-accent px-6 py-3 text-center font-semibold text-white shadow-lg shadow-teal-900/10 hover:bg-accent-dark"
            >
              Open Portfolio Workspace
            </Link>
            <Link
              href="/reports/demo"
              className="rounded-full border border-line bg-card px-6 py-3 text-center font-semibold hover:border-accent"
            >
              View Report Shell
            </Link>
          </div>
        </div>

        <aside className="rounded-[2rem] border border-line bg-card/85 p-5 shadow-2xl shadow-stone-900/10 backdrop-blur sm:p-6">
          <div className="flex flex-col gap-3 border-b border-line pb-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="font-mono text-xs uppercase tracking-[0.24em] text-muted">Backend</p>
              <h2 className="mt-1 text-2xl font-semibold">Phase 0 Status</h2>
            </div>
            <span
              className={`rounded-full px-3 py-1 text-sm font-semibold ${
                health ? "bg-teal-100 text-teal-800" : "bg-amber-100 text-amber-800"
              }`}
            >
              {health ? "Connected" : "Offline"}
            </span>
          </div>
          <dl className="mt-6 space-y-4 text-sm">
            <div className="flex flex-col gap-1 sm:flex-row sm:justify-between sm:gap-4">
              <dt className="text-muted">API base</dt>
              <dd className="break-all font-mono">{process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}</dd>
            </div>
            <div className="flex flex-col gap-1 sm:flex-row sm:justify-between sm:gap-4">
              <dt className="text-muted">Service</dt>
              <dd className="font-semibold">{health?.service ?? "Start FastAPI to connect"}</dd>
            </div>
            <div className="flex flex-col gap-1 sm:flex-row sm:justify-between sm:gap-4">
              <dt className="text-muted">Environment</dt>
              <dd className="font-semibold">{health?.env ?? "unknown"}</dd>
            </div>
          </dl>
        </aside>
      </section>
    </main>
  );
}
