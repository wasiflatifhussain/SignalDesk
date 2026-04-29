import Link from "next/link";

export default function PortfolioPage() {
  return (
    <main className="mx-auto min-h-screen w-full max-w-6xl px-6 py-8 sm:px-10">
      <Link href="/" className="font-mono text-sm font-semibold uppercase tracking-[0.28em] text-accent-dark">
        SignalDesk
      </Link>
      <section className="mt-12 rounded-[2rem] border border-line bg-card/85 p-8 shadow-xl shadow-stone-900/10">
        <p className="font-mono text-xs font-semibold uppercase tracking-[0.28em] text-muted">
          Phase 1 target
        </p>
        <h1 className="mt-4 text-4xl font-semibold tracking-[-0.04em]">Portfolio Workspace</h1>
        <p className="mt-4 max-w-2xl text-lg leading-8 text-muted">
          This page will manage holdings, calculate portfolio value, show allocation, and launch
          the Risk Analysis Report workflow.
        </p>
      </section>
    </main>
  );
}
