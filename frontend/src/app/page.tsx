import { AppNav } from "@/components/app-nav";
import { getHealth } from "@/lib/api";
import Link from "next/link";

const productStatus = [
  ["Portfolio workspace", "Live"],
  ["Risk report pipeline", "Live"],
  ["AI narrative layer", "Next"],
];

export default async function Home() {
  const health = await getHealth();

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-6xl flex-col px-4 py-6 sm:px-10 sm:py-8">
      <AppNav showAuth={false} />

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
            and AI-ready interpretation into one report-first workflow.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link
              href="/portfolio"
              className="rounded-full bg-accent px-6 py-3 text-center font-semibold text-white shadow-lg shadow-teal-900/10 hover:bg-accent-dark"
            >
              Open Portfolio Workspace
            </Link>
            <Link
              href="/reports"
              className="rounded-full border border-line px-6 py-3 text-center font-semibold text-accent-dark hover:border-accent"
            >
              View Reports
            </Link>
          </div>
        </div>

        <aside className="rounded-[2rem] border border-line bg-card/85 p-5 shadow-2xl shadow-stone-900/10 backdrop-blur sm:p-6">
          <div className="flex flex-col gap-3 border-b border-line pb-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="font-mono text-xs uppercase tracking-[0.24em] text-muted">System</p>
              <h2 className="mt-1 text-2xl font-semibold">Product Status</h2>
            </div>
            <span
              className={`rounded-full px-3 py-1 text-sm font-semibold ${
                health ? "bg-teal-100 text-teal-800" : "bg-amber-100 text-amber-800"
              }`}
            >
              {health ? "Connected" : "Offline"}
            </span>
          </div>
          <div className="mt-6 grid gap-3">
            {productStatus.map(([label, status]) => (
              <div key={label} className="flex items-center justify-between gap-4 rounded-[1rem] border border-line/70 bg-background/50 px-4 py-3">
                <span className="text-sm text-muted">{label}</span>
                <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                  status === "Live" ? "bg-teal-100 text-teal-800" : "bg-amber-100 text-amber-800"
                }`}>
                  {status}
                </span>
              </div>
            ))}
          </div>
          <dl className="mt-6 space-y-4 border-t border-line pt-5 text-sm">
            <div className="flex flex-col gap-1 sm:flex-row sm:justify-between sm:gap-4">
              <dt className="text-muted">API</dt>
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
