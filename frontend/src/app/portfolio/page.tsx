import { AppNav } from "@/components/app-nav";
import { AuthGate } from "@/components/auth";
import { PortfolioWorkspace } from "@/components/portfolio/portfolio-workspace";

export default function PortfolioPage() {
  return (
    <main className="mx-auto min-h-screen w-full max-w-7xl px-4 py-6 sm:px-10 sm:py-8">
      <AppNav active="portfolio" />

      <section className="py-8 sm:py-10">
        <p className="font-mono text-xs font-semibold uppercase tracking-[0.3em] text-accent-dark">
          Portfolio analysis
        </p>
        <h1 className="mt-4 max-w-4xl text-4xl font-semibold tracking-[-0.06em] sm:text-5xl">
          Portfolio Workspace
        </h1>
        <p className="mt-4 max-w-3xl text-lg leading-8 text-muted">
          Add holdings, refresh market data, then review value, P/L, weights, company
          metadata, allocation, and deterministic risk.
        </p>
      </section>

      <AuthGate>
        <PortfolioWorkspace />
      </AuthGate>
    </main>
  );
}
