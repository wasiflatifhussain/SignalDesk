import Link from "next/link";

import { PortfolioWorkspace } from "@/components/portfolio/portfolio-workspace";

export default function PortfolioPage() {
  return (
    <main className="mx-auto min-h-screen w-full max-w-7xl px-6 py-8 sm:px-10">
      <nav className="flex items-center justify-between border-b border-line pb-5">
        <Link href="/" className="font-mono text-sm font-semibold uppercase tracking-[0.28em]">
          SignalDesk
        </Link>
        <Link href="/reports/demo" className="rounded-full border border-line px-4 py-2 text-sm text-muted hover:border-accent">
          Report Shell
        </Link>
      </nav>

      <section className="py-10">
        <p className="font-mono text-xs font-semibold uppercase tracking-[0.3em] text-accent-dark">
          Phase 2
        </p>
        <h1 className="mt-4 max-w-4xl text-5xl font-semibold tracking-[-0.06em]">
          Portfolio Workspace
        </h1>
        <p className="mt-4 max-w-3xl text-lg leading-8 text-muted">
          Add holdings, refresh Alpha Vantage market data, then review baseline value, P/L,
          weights, company metadata, and allocation.
        </p>
      </section>

      <PortfolioWorkspace />
    </main>
  );
}
