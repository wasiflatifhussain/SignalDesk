import Link from "next/link";

import { AuthGate, AuthStatus } from "@/components/auth";
import { PortfolioWorkspace } from "@/components/portfolio/portfolio-workspace";

export default function PortfolioPage() {
  return (
    <main className="mx-auto min-h-screen w-full max-w-7xl px-4 py-6 sm:px-10 sm:py-8">
      <nav className="flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-center sm:justify-between">
        <Link href="/" className="font-mono text-sm font-semibold uppercase tracking-[0.28em]">
          SignalDesk
        </Link>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <Link href="/reports" className="inline-flex justify-center rounded-full border border-line px-4 py-2 text-sm text-muted hover:border-accent">
            Reports
          </Link>
          <AuthStatus />
        </div>
      </nav>

      <section className="py-8 sm:py-10">
        <p className="font-mono text-xs font-semibold uppercase tracking-[0.3em] text-accent-dark">
          Phase 4
        </p>
        <h1 className="mt-4 max-w-4xl text-4xl font-semibold tracking-[-0.06em] sm:text-5xl">
          Portfolio Workspace
        </h1>
        <p className="mt-4 max-w-3xl text-lg leading-8 text-muted">
          Add holdings, refresh Alpha Vantage market data, then review baseline value, P/L,
          weights, company metadata, and allocation.
        </p>
      </section>

      <AuthGate>
        <PortfolioWorkspace />
      </AuthGate>
    </main>
  );
}
