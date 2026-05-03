"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";

import { AuthGate, AuthStatus } from "@/components/auth";
import { listReports, ReportListItem } from "@/lib/api";

const currencyFormatter = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});

function formatCurrency(value: number | null): string {
  return value === null ? "Unavailable" : currencyFormatter.format(value);
}

function formatDate(value: string | null): string {
  if (!value) return "Not generated";
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function statusClass(status: ReportListItem["status"]): string {
  if (status === "completed") return "border-teal-200 bg-teal-50 text-teal-800";
  if (status === "failed") return "border-red-200 bg-red-50 text-red-800";
  if (status === "running") return "border-amber-200 bg-amber-50 text-amber-800";
  return "border-line bg-stone-100 text-muted";
}

function riskClass(label: string | null): string {
  if (label === "high") return "border-red-200 bg-red-50 text-red-800";
  if (label === "elevated") return "border-amber-200 bg-amber-50 text-amber-800";
  if (label === "moderate") return "border-yellow-200 bg-yellow-50 text-yellow-800";
  if (label === "low") return "border-teal-200 bg-teal-50 text-teal-800";
  return "border-line bg-stone-100 text-muted";
}

function ReportsList() {
  const [reports, setReports] = useState<ReportListItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadReports() {
      setIsLoading(true);
      setError(null);
      try {
        const nextReports = await listReports();
        if (active) setReports(nextReports);
      } catch (err) {
        if (!active) return;
        const message = err instanceof Error ? err.message : "Unable to load reports.";
        setError(message);
        toast.error(message);
      } finally {
        if (active) setIsLoading(false);
      }
    }

    void loadReports();
    return () => {
      active = false;
    };
  }, []);

  const latestReport = useMemo(() => reports[0] ?? null, [reports]);

  if (isLoading) {
    return (
      <section className="rounded-[1.25rem] border border-line bg-card/90 p-5 text-muted">
        Loading reports...
      </section>
    );
  }

  if (error) {
    return (
      <section className="rounded-[1.25rem] border border-red-200 bg-red-50 p-5 text-red-900">
        {error}
      </section>
    );
  }

  if (reports.length === 0) {
    return (
      <section className="rounded-[1.25rem] border border-line bg-card/90 p-5 shadow-lg shadow-stone-900/5">
        <h2 className="text-2xl font-semibold">No reports yet</h2>
        <p className="mt-3 max-w-2xl text-sm leading-6 text-muted">
          Run a risk analysis from your portfolio workspace. Once it finishes, reports will appear here.
        </p>
        <Link
          href="/portfolio"
          className="mt-5 inline-flex rounded-full bg-accent px-5 py-3 text-sm font-semibold text-white hover:bg-accent-dark"
        >
          Open Portfolio
        </Link>
      </section>
    );
  }

  return (
    <div className="grid gap-6">
      {latestReport ? (
        <section className="rounded-[1.25rem] border border-accent/30 bg-teal-50/70 p-5 shadow-lg shadow-stone-900/5">
          <p className="font-mono text-xs font-semibold uppercase text-accent-dark">Latest Report</p>
          <div className="mt-3 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <div className="min-w-0">
              <h2 className="break-words text-2xl font-semibold">
                Risk Analysis Report
              </h2>
              <p className="mt-1 text-sm text-muted">
                Generated {formatDate(latestReport.generated_at)}
              </p>
            </div>
            <Link
              href={`/reports/${latestReport.id}`}
              className="inline-flex justify-center rounded-full bg-accent px-5 py-3 text-sm font-semibold text-white hover:bg-accent-dark"
            >
              Open latest
            </Link>
          </div>
        </section>
      ) : null}

      <section className="grid gap-4">
        {reports.map((report) => (
          <article
            key={report.id}
            className="min-w-0 rounded-[1.25rem] border border-line bg-card/90 p-5 shadow-lg shadow-stone-900/5"
          >
            <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="break-words text-xl font-semibold">
                    Risk Analysis Report
                  </h2>
                  <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold capitalize ${statusClass(report.status)}`}>
                    {report.status}
                  </span>
                  <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold capitalize ${riskClass(report.overall_risk_label)}`}>
                    {report.overall_risk_label ?? "risk unavailable"}
                  </span>
                </div>
                <dl className="mt-4 grid gap-3 text-sm text-muted sm:grid-cols-3">
                  <div>
                    <dt className="font-semibold text-foreground">Generated</dt>
                    <dd className="mt-1">{formatDate(report.generated_at)}</dd>
                  </div>
                  <div>
                    <dt className="font-semibold text-foreground">Portfolio Value</dt>
                    <dd className="mt-1">{formatCurrency(report.portfolio_value)}</dd>
                  </div>
                  <div>
                    <dt className="font-semibold text-foreground">News Items</dt>
                    <dd className="mt-1">{report.news_count}</dd>
                  </div>
                </dl>
                {report.error_message ? (
                  <p className="mt-3 text-sm leading-6 text-red-800">{report.error_message}</p>
                ) : null}
              </div>
              <Link
                href={`/reports/${report.id}`}
                className="inline-flex shrink-0 justify-center rounded-full border border-line px-4 py-2 text-sm font-semibold hover:border-accent"
              >
                Open report
              </Link>
            </div>
          </article>
        ))}
      </section>
    </div>
  );
}

export default function ReportsPage() {
  return (
    <main className="mx-auto min-h-screen w-full max-w-7xl px-4 py-6 sm:px-10 sm:py-8">
      <nav className="flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-center sm:justify-between">
        <Link href="/" className="font-mono text-xs font-semibold uppercase sm:text-sm">
          SignalDesk
        </Link>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <Link href="/portfolio" className="inline-flex justify-center rounded-full border border-line px-4 py-2 text-sm text-muted hover:border-accent">
            Portfolio
          </Link>
          <Link href="/reports" className="inline-flex justify-center rounded-full border border-accent px-4 py-2 text-sm font-semibold text-accent-dark">
            Reports
          </Link>
          <AuthStatus />
        </div>
      </nav>

      <section className="py-8 sm:py-10">
        <p className="font-mono text-xs font-semibold uppercase text-accent-dark">
          Report History
        </p>
        <h1 className="mt-4 max-w-4xl text-3xl font-semibold sm:text-5xl">
          Saved risk analysis reports
        </h1>
        <p className="mt-4 max-w-3xl text-base leading-7 text-muted sm:text-lg sm:leading-8">
          Open the latest analysis or review earlier report snapshots generated from your portfolio.
        </p>
      </section>

      <AuthGate>
        <ReportsList />
      </AuthGate>
    </main>
  );
}
