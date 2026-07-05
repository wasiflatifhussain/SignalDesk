"use client";

import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import type { FocusEvent, MouseEvent, ReactNode } from "react";
import { toast } from "sonner";

import { AppNav } from "@/components/app-nav";
import { useAuth } from "@/components/auth";
import { ReportCopilotPanel } from "@/components/reports/report-copilot-panel";
import { getApiErrorMessage, getReport, Report } from "@/lib/api";

const currencyFormatter = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});

function formatCurrency(value: number): string {
  return currencyFormatter.format(value);
}

function formatPercent(value: number | null): string {
  if (value === null) return "Unavailable";
  return `${(value * 100).toFixed(2)}%`;
}

function formatDate(value: string | null): string {
  if (!value) return "Not generated";
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function formatScore(value: number | null | undefined): string {
  return typeof value === "number" ? value.toFixed(3) : "n/a";
}

function labelClass(label: string): string {
  if (label === "high") return "border-red-200 bg-red-50 text-red-800";
  if (label === "elevated") return "border-amber-200 bg-amber-50 text-amber-800";
  if (label === "moderate") return "border-yellow-200 bg-yellow-50 text-yellow-800";
  if (label === "low") return "border-teal-200 bg-teal-50 text-teal-800";
  return "border-line bg-stone-100 text-muted";
}

function confidenceClass(label: string): string {
  if (label === "high") return "border-amber-300 bg-amber-50 text-amber-900";
  if (label === "moderate") return "border-amber-200 bg-amber-50 text-amber-800";
  return "border-red-200 bg-red-50 text-red-800";
}

type TooltipState = {
  text: string;
  x: number;
  y: number;
} | null;

type QueuedCopilotQuestion = {
  id: number;
  question: string;
};

export default function ReportPage() {
  const params = useParams<{ reportId: string }>();
  const reportId = params.reportId;
  const { isAuthLoading, session } = useAuth();
  const userId = session?.user.id;
  const [report, setReport] = useState<Report | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [newsImpactView, setNewsImpactView] = useState<"top10" | "all">("top10");
  const [tooltip, setTooltip] = useState<TooltipState>(null);
  const [isConfidenceOpen, setIsConfidenceOpen] = useState(false);
  const [isCopilotOpen, setIsCopilotOpen] = useState(false);
  const [queuedCopilotQuestion, setQueuedCopilotQuestion] = useState<QueuedCopilotQuestion | null>(null);

  useEffect(() => {
    if (isAuthLoading || !userId) return;

    let active = true;
    async function loadReport() {
      setIsLoading(true);
      setError(null);
      try {
        const nextReport = await getReport(reportId);
        if (!active) return;
        setReport(nextReport);
      } catch (err) {
        if (!active) return;
        const message = getApiErrorMessage(err, "Unable to load report.");
        setError(message);
        toast.error(message);
      } finally {
        if (active) setIsLoading(false);
      }
    }

    void loadReport();
    return () => {
      active = false;
    };
  }, [isAuthLoading, reportId, userId]);

  useEffect(() => {
    if (!isConfidenceOpen && !isCopilotOpen) return;

    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setIsConfidenceOpen(false);
        setIsCopilotOpen(false);
      }
    }

    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [isConfidenceOpen, isCopilotOpen]);

  const data = report?.report_json;
  const sortedDrivers = useMemo(
    () => [...(data?.risk.drivers ?? [])].sort((a, b) => b.severity - a.severity),
    [data],
  );
  const visibleNewsImpacts = useMemo(() => {
    const impacts = data?.news_impacts ?? [];
    return newsImpactView === "top10" ? impacts.slice(0, 10) : impacts;
  }, [data, newsImpactView]);
  const aiAnalysis = data?.ai_analysis;
  const aiReview = data?.ai_review;
  const isReviewUnavailable = Boolean(!aiReview && data?.ai_metadata?.review?.enabled);
  const shouldShowConfidenceControl = Boolean(aiReview || isReviewUnavailable);
  const reviewFindings = aiReview
    ? [...aiReview.skeptical_points, ...aiReview.unsupported_or_weak_claims]
    : [];
  const aiNewsByKey = useMemo(() => {
    const entries = new Map<string, NonNullable<typeof aiAnalysis>["news_impact_explanations"][number]>();
    for (const item of aiAnalysis?.news_impact_explanations ?? []) {
      if (item.news_id) entries.set(item.news_id, item);
      if (item.source_url) entries.set(item.source_url, item);
      entries.set(`${item.ticker}-${item.title}`, item);
    }
    return entries;
  }, [aiAnalysis]);
  const aiHoldingNotesByTicker = useMemo(() => {
    const entries = new Map<string, NonNullable<typeof aiAnalysis>["holding_notes"][number]>();
    for (const item of aiAnalysis?.holding_notes ?? []) {
      entries.set(item.ticker, item);
    }
    return entries;
  }, [aiAnalysis]);
  function metricTooltipProps(text: string) {
    return {
      onMouseEnter: (event: MouseEvent<HTMLElement>) =>
        setTooltip({ text, x: event.clientX, y: event.clientY }),
      onMouseMove: (event: MouseEvent<HTMLElement>) =>
        setTooltip({ text, x: event.clientX, y: event.clientY }),
      onMouseLeave: () => setTooltip(null),
      onFocus: (event: FocusEvent<HTMLElement>) => {
        const rect = event.currentTarget.getBoundingClientRect();
        setTooltip({ text, x: rect.left + rect.width / 2, y: rect.top });
      },
      onBlur: () => setTooltip(null),
    };
  }

  function MetricTerm({
    children,
    tooltip: tooltipText,
  }: {
    children: ReactNode;
    tooltip: string;
  }) {
    return (
      <button
        type="button"
        className="inline text-left font-semibold text-accent-dark underline decoration-accent/35 underline-offset-4 hover:text-accent"
        {...metricTooltipProps(tooltipText)}
      >
        {children}
      </button>
    );
  }

  function openConfidenceReview() {
    setIsCopilotOpen(false);
    setIsConfidenceOpen(true);
  }

  function openReportCopilot() {
    setIsConfidenceOpen(false);
    setIsCopilotOpen(true);
  }

  function askCopilotQuestion(question: string) {
    setQueuedCopilotQuestion(null);
    openReportCopilot();
    window.setTimeout(() => {
      setQueuedCopilotQuestion({ id: Date.now(), question });
    }, 0);
  }

  return (
    <main className="mx-auto min-h-screen w-full max-w-7xl px-4 pb-24 pt-6 sm:px-10 sm:py-8">
      <AppNav active="reports" />

      {!isAuthLoading && !session ? (
        <section className="mt-8 rounded-[1.5rem] border border-line bg-card/90 p-6 text-muted">
          Sign in to view this report.
        </section>
      ) : isLoading ? (
        <section className="py-12 text-muted">Loading report...</section>
      ) : error ? (
        <section className="mt-8 rounded-[1.5rem] border border-red-200 bg-red-50 p-6 text-red-900">
          {error}
        </section>
      ) : !report || !data ? (
        <section className="mt-8 rounded-[1.5rem] border border-red-200 bg-red-50 p-6 text-red-950">
          <p className="font-mono text-xs font-semibold uppercase tracking-[0.18em] text-red-800">
            Report unavailable
          </p>
          <h1 className="mt-3 text-2xl font-semibold">
            {report?.status === "failed" ? "Report generation failed" : "Report data is unavailable"}
          </h1>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-red-900">
            {report?.error_message ??
              "This report does not include a readable report snapshot. Try running a fresh risk analysis from the portfolio workspace."}
          </p>
        </section>
      ) : (
        <div className="space-y-6 py-6 sm:space-y-8 sm:py-8">
          <section className="grid gap-6 lg:grid-cols-[1.2fr_0.8fr]">
            <div className="min-w-0">
              <p className="font-mono text-xs font-semibold uppercase text-accent-dark">
                {aiAnalysis ? "AI Risk Report" : "Deterministic Risk Report"}
              </p>
              <h1 className="mt-4 max-w-4xl break-words text-3xl font-semibold sm:text-5xl">
                Risk Analysis Report
              </h1>
              <p className="mt-4 max-w-3xl text-base leading-7 text-muted sm:text-lg sm:leading-8">
                Report generated {formatDate(report.generated_at)} from holdings, risk metrics,
                company metadata, ranked news, and source-grounded analysis.
              </p>
            </div>
            <aside className="min-w-0 rounded-[1.25rem] border border-line bg-card/90 p-4 shadow-lg shadow-stone-900/5 sm:rounded-[1.5rem] sm:p-5">
              <dl className="space-y-3 text-sm">
                <div className="flex flex-wrap justify-between gap-x-4 gap-y-1">
                  <dt className="text-muted">Status</dt>
                  <dd className="font-semibold capitalize">{report.status}</dd>
                </div>
                <div className="flex flex-wrap justify-between gap-x-4 gap-y-1">
                  <dt className="text-muted">Generated</dt>
                  <dd className="text-right font-semibold">{formatDate(report.generated_at)}</dd>
                </div>
                <div className="flex flex-wrap justify-between gap-x-4 gap-y-1">
                  <dt className="text-muted">Portfolio Value</dt>
                  <dd className="text-right font-semibold">
                    {formatCurrency(data.portfolio.summary.total_value)}
                  </dd>
                </div>
                <div className="flex flex-wrap justify-between gap-x-4 gap-y-1">
                  <dt className="text-muted">Overall Risk</dt>
                  <dd className={`rounded-full border px-2.5 py-1 text-xs font-semibold capitalize ${labelClass(data.risk.overall_label)}`}>
                    {data.risk.overall_label}
                  </dd>
                </div>
                <div className="flex flex-wrap justify-between gap-x-4 gap-y-1">
                  <dt className="text-muted">AI Status</dt>
                  <dd className="text-right font-semibold capitalize">
                    {data.ai_metadata?.status ?? "not available"}
                  </dd>
                </div>
              </dl>
            </aside>
          </section>

          <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {sortedDrivers.map((driver) => (
              <article key={driver.key} className="min-w-0 rounded-[1.25rem] border border-line bg-card/90 p-4 shadow-lg shadow-stone-900/5 sm:p-5">
                <div className="flex items-start justify-between gap-3">
                  <h2 className="min-w-0 break-words text-sm font-semibold text-muted">{driver.title}</h2>
                  <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold capitalize ${labelClass(driver.label)}`}>
                    {driver.label}
                  </span>
                </div>
                <p className="mt-3 text-2xl font-semibold">
                  {formatPercent(driver.value)}
                </p>
                <p className="mt-3 text-xs leading-5 text-muted">{driver.description}</p>
              </article>
            ))}
          </section>

          {aiAnalysis ? (
            <section className="rounded-[1.25rem] border border-line bg-card/90 p-4 shadow-lg shadow-stone-900/5 sm:rounded-[1.5rem] sm:p-5">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div>
                  <h2 className="text-2xl font-semibold">Executive Summary</h2>
                  <p className="mt-1 text-xs text-muted">
                    {data.ai_metadata?.status === "generated"
                      ? `Generated with ${report.ai_model ?? data.ai_metadata?.model ?? "configured model"}`
                      : data.ai_metadata?.reason ?? "Using deterministic fallback analysis."}
                  </p>
                </div>
                <span className={`w-fit rounded-full border px-2.5 py-1 text-xs font-semibold capitalize ${labelClass(aiAnalysis.executive_summary.risk_posture)}`}>
                  {aiAnalysis.executive_summary.risk_posture}
                </span>
              </div>
              <p className="mt-4 max-w-5xl text-sm leading-6 text-muted">
                {aiAnalysis.executive_summary.summary}
              </p>
              <div className="mt-5 grid gap-3 md:grid-cols-2">
                {aiAnalysis.executive_summary.key_takeaways.map((takeaway, index) => (
                  <p
                    key={`${takeaway}-${index}`}
                    className="rounded-xl border border-line bg-background/60 p-3 text-sm leading-6"
                  >
                    {takeaway}
                  </p>
                ))}
              </div>
              {aiAnalysis.executive_summary.data_limitations.length > 0 ? (
                <p className="mt-4 text-xs leading-5 text-muted">
                  {aiAnalysis.executive_summary.data_limitations.join(" ")}
                </p>
              ) : null}
            </section>
          ) : null}

          {data.risk.data_warnings.length > 0 ? (
            <section className="rounded-[1.25rem] border border-amber-200 bg-amber-50 p-5 text-sm leading-6 text-amber-900">
              <h2 className="font-semibold">Data Notes</h2>
              <p className="mt-2">{data.risk.data_warnings.join(" ")}</p>
            </section>
          ) : null}

          {aiAnalysis?.risk_driver_explanations.length ? (
            <section className="rounded-[1.25rem] border border-line bg-card/90 p-4 shadow-lg shadow-stone-900/5 sm:rounded-[1.5rem] sm:p-5">
              <h2 className="text-2xl font-semibold">AI Risk Explanations</h2>
              <div className="mt-5 grid gap-4 lg:grid-cols-2">
                {aiAnalysis.risk_driver_explanations.map((driver) => (
                  <article key={driver.driver_key} className="border-t border-line pt-4 first:border-t-0 lg:first:border-t">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <h3 className="font-semibold">{driver.title}</h3>
                      <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold capitalize ${labelClass(driver.severity)}`}>
                        {driver.severity}
                      </span>
                    </div>
                    <p className="mt-2 text-sm leading-6 text-muted">{driver.explanation}</p>
                    {driver.supporting_evidence.length > 0 ? (
                      <div className="mt-3 flex flex-wrap gap-2">
                        {driver.supporting_evidence.map((evidence, index) => (
                          <span key={`${driver.driver_key}-${index}`} className="max-w-full break-all rounded-full border border-line px-3 py-1 text-xs text-muted">
                            {evidence}
                          </span>
                        ))}
                      </div>
                    ) : null}
                  </article>
                ))}
              </div>
            </section>
          ) : null}

          <section className="grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
            <div className="min-w-0 overflow-hidden rounded-[1.25rem] border border-line bg-card/90 p-4 shadow-lg shadow-stone-900/5 sm:rounded-[1.5rem] sm:p-5">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                  <h2 className="text-2xl font-semibold">News Impact</h2>
                  <p className="mt-1 text-xs text-muted">
                    Showing {visibleNewsImpacts.length} of {data.news_impacts.length} ranked items.
                  </p>
                </div>
                <div className="grid w-full grid-cols-2 rounded-full border border-line bg-background/70 p-1 text-xs font-semibold sm:w-auto">
                  <button
                    type="button"
                    onClick={() => setNewsImpactView("top10")}
                    className={`rounded-full px-3 py-1.5 transition ${
                      newsImpactView === "top10"
                        ? "bg-accent text-white"
                        : "text-muted hover:text-foreground"
                    }`}
                  >
                    Top 10
                  </button>
                  <button
                    type="button"
                    onClick={() => setNewsImpactView("all")}
                    className={`rounded-full px-3 py-1.5 transition ${
                      newsImpactView === "all"
                        ? "bg-accent text-white"
                        : "text-muted hover:text-foreground"
                    }`}
                  >
                    All
                  </button>
                </div>
              </div>
              <div className="mt-5 overflow-x-hidden sm:-mr-3 sm:max-h-[46rem] sm:overflow-y-auto sm:pr-3">
                <div className="grid gap-4">
                {data.news_impacts.length === 0 ? (
                  <p className="text-sm text-muted">
                    No ranked portfolio news was available for this report.
                  </p>
                ) : (
                  visibleNewsImpacts.map((item, index) => (
                    <article
                      key={`${item.ticker}-${item.url ?? item.title}-${index}`}
                      className="border-t border-line pt-4 first:border-t-0 first:pt-0"
                    >
                      {(() => {
                        const aiNews =
                          (item.news_id ? aiNewsByKey.get(item.news_id) : undefined) ??
                          (item.url ? aiNewsByKey.get(item.url) : undefined) ??
                          aiNewsByKey.get(`${item.ticker}-${item.title}`);
                        return (
                          <>
                      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                      <div className="min-w-0">
                        <p className="font-mono text-xs font-semibold text-accent-dark">
                          {item.ticker} / {item.sentiment_label}
                        </p>
                          <h3 className="mt-1 break-words font-semibold">{item.title}</h3>
                        </div>
                      <span className="shrink-0 text-sm text-muted">
                        <MetricTerm
                          tooltip="The holding's share of your total portfolio value. Larger weights make matching news more important to this report."
                        >
                          Weight {formatPercent(item.holding_weight)}
                        </MetricTerm>
                      </span>
                    </div>
                      <div className="mt-3 grid gap-2 text-xs text-muted sm:grid-cols-3">
                        <span>
                          <MetricTerm
                            tooltip="A portfolio-weighted relevance score based on Alpha Vantage ticker relevance and your holding weight."
                          >
                            Relevance {formatScore(item.portfolio_relevance_score ?? item.relevance_score)}
                          </MetricTerm>
                        </span>
                        <span>
                          <MetricTerm
                            tooltip="Ticker sentiment score multiplied by article relevance and holding weight. Negative values mean bearish exposure."
                          >
                            Sentiment exposure {formatScore(item.news_sentiment_exposure)}
                          </MetricTerm>
                        </span>
                        <span>
                          <MetricTerm
                            tooltip="A deterministic score combining portfolio relevance, negative sentiment exposure, and recency."
                          >
                            Risk score {formatScore(item.news_risk_score)}
                          </MetricTerm>
                        </span>
                      </div>
                      <div className="mt-3 space-y-3">
                        <div>
                          <p className="font-mono text-[11px] font-semibold uppercase text-accent-dark">
                            Article summary
                          </p>
                          <p className="mt-1 text-sm leading-6 text-muted">
                            {item.summary ?? "No summary available."}
                          </p>
                        </div>
                        {aiNews?.portfolio_impact ? (
                        <div>
                          <p className="font-mono text-[11px] font-semibold uppercase text-accent-dark">
                            AI portfolio impact
                          </p>
                          <p className="mt-1 text-sm leading-6 text-muted">
                            {aiNews.portfolio_impact}
                          </p>
                        </div>
                        ) : null}
                      </div>
                      {item.url ? (
                        <a
                          href={item.url}
                          target="_blank"
                          rel="noreferrer"
                          className="mt-3 inline-block rounded-full border border-accent/30 bg-teal-50 px-3 py-1.5 text-sm font-semibold text-accent-dark underline decoration-accent/40 underline-offset-4 hover:border-accent hover:bg-teal-100"
                        >
                          Open source
                        </a>
                      ) : null}
                          </>
                        );
                      })()}
                    </article>
                  ))
                )}
                </div>
              </div>
            </div>

            <div className="min-w-0 overflow-hidden rounded-[1.25rem] border border-line bg-card/90 p-4 shadow-lg shadow-stone-900/5 sm:rounded-[1.5rem] sm:p-5">
              <h2 className="text-2xl font-semibold">Holding Notes</h2>
              <div className="mt-5 overflow-x-hidden sm:-mr-3 sm:max-h-[46rem] sm:overflow-y-auto sm:pr-3">
                <div className="grid gap-4">
                  {data.holding_notes.map((holding) => (
                    <article key={holding.ticker} className="border-t border-line pt-4 first:border-t-0 first:pt-0">
                      {(() => {
                        const aiHolding = aiHoldingNotesByTicker.get(holding.ticker);
                        return (
                          <>
                      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                        <h3 className="font-mono text-lg font-semibold">{holding.ticker}</h3>
                        <span className="text-sm text-muted">{formatPercent(holding.weight)}</span>
                      </div>
                      <p className="mt-1 break-words text-sm text-muted">
                        {holding.company_name ?? "Company name unavailable"} / {holding.sector ?? "Unclassified"}
                      </p>
                      <p className="mt-2 text-sm leading-6">{aiHolding?.note ?? holding.note}</p>
                      {aiHolding ? (
                        <div className="mt-3 grid gap-3 text-xs leading-5 text-muted sm:grid-cols-2">
                          <p>
                            <span className="font-semibold text-foreground">Bull:</span>{" "}
                            {aiHolding.bull_case}
                          </p>
                          <p>
                            <span className="font-semibold text-foreground">Bear:</span>{" "}
                            {aiHolding.bear_case}
                          </p>
                          {aiHolding.monitoring_point ? (
                            <p className="sm:col-span-2">
                              <span className="font-semibold text-foreground">Monitor:</span>{" "}
                              {aiHolding.monitoring_point}
                            </p>
                          ) : null}
                          {aiHolding.evidence_used?.length ? (
                            <div className="flex flex-wrap gap-2 sm:col-span-2">
                              {aiHolding.evidence_used.map((evidence, index) => (
                                <span
                                  key={`${holding.ticker}-evidence-${index}`}
                                  className="max-w-full break-all rounded-full border border-line px-2.5 py-1 text-[11px] text-muted"
                                >
                                  {evidence}
                                </span>
                              ))}
                            </div>
                          ) : null}
                        </div>
                      ) : null}
                          </>
                        );
                      })()}
                    </article>
                  ))}
                </div>
              </div>
            </div>
          </section>

          <section className="min-w-0 rounded-[1.25rem] border border-line bg-card/90 p-4 shadow-lg shadow-stone-900/5 sm:rounded-[1.5rem] sm:p-5">
            <h2 className="text-2xl font-semibold">Client-Ready Briefing</h2>
            <p className="mt-3 max-w-4xl text-sm leading-6 text-muted">
              {aiAnalysis?.client_briefing ?? data.client_briefing}
            </p>
            <p className="mt-3 break-words text-xs leading-5 text-muted">
              News fetched per top-weighted holding: {data.news_fetch?.requested_tickers?.join(", ") || "not recorded for this report"}.
            </p>
            <div className="mt-5 grid gap-2 sm:grid-cols-2">
              {(aiAnalysis?.suggested_questions ?? data.suggested_questions).map((question, index) => (
                <button
                  key={`${question}-${index}`}
                  type="button"
                  onClick={() => askCopilotQuestion(question)}
                  className="max-w-full cursor-pointer break-words rounded-xl border border-line bg-background/60 px-3 py-2 text-left text-sm leading-6 text-muted transition hover:border-accent/40 hover:bg-teal-50 hover:text-foreground focus:outline-none focus:ring-2 focus:ring-accent/25"
                >
                  {question}
                </button>
              ))}
            </div>
          </section>

        </div>
      )}
      {report && data ? (
        <div className="fixed bottom-3 left-3 right-3 z-40 grid grid-cols-2 gap-2 rounded-full border border-line bg-card/95 p-1.5 shadow-2xl shadow-stone-900/20 backdrop-blur sm:pointer-events-none sm:bottom-auto sm:left-auto sm:right-0 sm:top-1/2 sm:block sm:border-0 sm:bg-transparent sm:p-0 sm:shadow-none sm:backdrop-blur-0">
          {shouldShowConfidenceControl ? (
            <button
              type="button"
              onClick={openConfidenceReview}
              className={`group flex min-h-10 items-center justify-center rounded-full border px-3 py-2 text-xs font-semibold transition-all duration-200 hover:-translate-y-0.5 hover:shadow-lg focus:outline-none focus:ring-2 focus:ring-amber-300/40 sm:pointer-events-auto sm:fixed sm:right-0 sm:top-1/2 sm:min-h-0 sm:-translate-y-1/2 sm:translate-x-2 sm:rounded-l-2xl sm:rounded-r-none sm:px-3 sm:py-4 sm:shadow-xl sm:shadow-stone-900/15 sm:hover:translate-x-0 sm:hover:-translate-y-1/2 ${
                aiReview ? confidenceClass(aiReview.confidence_label) : "border-amber-300 bg-amber-50 text-amber-900"
              }`}
              aria-label="Open report confidence review"
            >
              <span className="sm:[writing-mode:vertical-rl] sm:rotate-180">
                Report Confidence
                {aiReview ? (
                  <>
                    <span className="text-muted/60">: </span>
                    <span className="font-bold text-amber-700 transition-colors group-hover:text-amber-900">
                      {(aiReview.confidence_score * 100).toFixed(0)}%
                    </span>
                  </>
                ) : null}
              </span>
            </button>
          ) : null}
          <button
            type="button"
            onClick={openReportCopilot}
            className={`${shouldShowConfidenceControl ? "" : "col-span-2"} group flex min-h-10 items-center justify-center rounded-full border border-accent/25 bg-teal-50 px-3 py-2 text-xs font-semibold text-accent-dark transition-all duration-200 hover:-translate-y-0.5 hover:border-accent/40 hover:bg-teal-100 hover:shadow-lg focus:outline-none focus:ring-2 focus:ring-accent/30 sm:pointer-events-auto sm:fixed sm:right-0 sm:top-[calc(50%+9.25rem)] sm:min-h-0 sm:-translate-y-1/2 sm:translate-x-2 sm:rounded-l-2xl sm:rounded-r-none sm:px-3 sm:py-4 sm:shadow-xl sm:shadow-stone-900/15 sm:hover:translate-x-0 sm:hover:-translate-y-1/2`}
            aria-label="Open report copilot"
          >
            <span className="sm:[writing-mode:vertical-rl] sm:rotate-180">
              Report Copilot
            </span>
          </button>
        </div>
      ) : null}

      {isConfidenceOpen && shouldShowConfidenceControl ? (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-stone-950/35 p-3 backdrop-blur-sm sm:items-center sm:p-6"
          style={{ animation: "confidenceOverlayIn 160ms ease-out" }}
          onClick={() => setIsConfidenceOpen(false)}
        >
          <section
            className="max-h-[88vh] w-full max-w-3xl overflow-hidden rounded-[1.25rem] border border-line bg-card shadow-2xl shadow-stone-950/25 sm:rounded-[1.5rem]"
            style={{ animation: "confidencePanelIn 180ms ease-out" }}
            onClick={(event) => event.stopPropagation()}
            role="dialog"
            aria-modal="true"
            aria-labelledby="report-confidence-title"
          >
            <div className="max-h-[88vh] overflow-y-auto p-4 pr-6 sm:p-6 sm:pr-8">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="font-mono text-xs font-semibold uppercase text-accent-dark">
                  AI Audit
                </p>
                <h2 id="report-confidence-title" className="mt-2 text-2xl font-semibold">
                  Report Confidence
                </h2>
                <p className="mt-1 text-xs text-muted">
                  {aiReview
                    ? `Reviewed with ${data?.ai_metadata?.review?.model ?? "configured review model"}`
                    : "Review details are unavailable for this report."}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setIsConfidenceOpen(false)}
                className="grid size-9 shrink-0 place-items-center rounded-full border border-line text-lg leading-none text-muted transition hover:border-accent/40 hover:text-foreground"
                aria-label="Close report confidence"
              >
                ×
              </button>
            </div>

            {aiReview ? (
              <>
                <div className="mt-5 flex flex-col gap-3 rounded-xl border border-line bg-background/60 p-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <p className="text-sm font-semibold">Confidence Score</p>
                    <p className="mt-1 text-sm leading-6 text-muted">{aiReview.summary}</p>
                  </div>
                  <span className={`w-fit rounded-full border px-3 py-1.5 text-sm font-semibold capitalize ${confidenceClass(aiReview.confidence_label)}`}>
                    {(aiReview.confidence_score * 100).toFixed(0)}% {aiReview.confidence_label}
                  </span>
                </div>

                <div className="mt-5 grid gap-4 md:grid-cols-2">
                  {aiReview.strengths.length > 0 ? (
                    <div className="rounded-xl border border-line bg-background/60 p-4">
                      <h3 className="text-sm font-semibold">Strengths</h3>
                      <div className="mt-3 space-y-2 text-sm leading-6 text-muted">
                        {aiReview.strengths.map((strength, index) => (
                          <p key={`strength-${index}`}>{strength}</p>
                        ))}
                      </div>
                    </div>
                  ) : null}
                  {aiReview.missing_context.length > 0 ? (
                    <div className="rounded-xl border border-line bg-background/60 p-4">
                      <h3 className="text-sm font-semibold">Missing Context</h3>
                      <div className="mt-3 space-y-2 text-sm leading-6 text-muted">
                        {aiReview.missing_context.map((item, index) => (
                          <p key={`missing-${index}`}>{item}</p>
                        ))}
                      </div>
                    </div>
                  ) : null}
                </div>

                {reviewFindings.length > 0 ? (
                  <div className="mt-5 grid gap-3">
                    <h3 className="text-sm font-semibold">Skeptical Points</h3>
                    {reviewFindings.map((finding, index) => (
                      <article
                        key={`${finding.section}-${index}`}
                        className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-950"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold">{finding.section}</span>
                          <span className="rounded-full border border-amber-300 px-2 py-0.5 text-[11px] font-semibold uppercase">
                            {finding.severity}
                          </span>
                        </div>
                        <p className="mt-2 font-medium">{finding.claim_or_issue}</p>
                        <p className="mt-1">{finding.reason}</p>
                        <p className="mt-1 text-amber-900">{finding.suggested_user_interpretation}</p>
                      </article>
                    ))}
                  </div>
                ) : null}

                {aiReview.follow_up_questions.length > 0 ? (
                  <div className="mt-5">
                    <h3 className="text-sm font-semibold">Follow-Up Questions</h3>
                    <div className="mt-3 grid gap-2 sm:grid-cols-2">
                      {aiReview.follow_up_questions.map((question, index) => (
                        <span
                          key={`review-question-${index}`}
                          className="max-w-full break-words rounded-xl border border-line bg-background/60 px-3 py-2 text-sm leading-6 text-muted"
                        >
                          {question}
                        </span>
                      ))}
                    </div>
                  </div>
                ) : null}
              </>
            ) : (
              <p className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-950">
                Report confidence review was enabled but unavailable
                {data?.ai_metadata?.review?.reason ? `: ${data.ai_metadata.review.reason}` : "."}
              </p>
            )}
            </div>
          </section>
        </div>
      ) : null}

      {isCopilotOpen && report && data ? (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-stone-950/35 p-3 backdrop-blur-sm sm:items-stretch sm:justify-end sm:p-0"
          style={{ animation: "confidenceOverlayIn 160ms ease-out" }}
          onClick={() => setIsCopilotOpen(false)}
        >
          <section
            className="flex max-h-[92vh] w-full max-w-2xl flex-col overflow-hidden rounded-t-[1.5rem] border border-line bg-card shadow-2xl shadow-stone-950/25 sm:h-screen sm:max-h-none sm:rounded-l-[1.75rem] sm:rounded-r-none sm:border-y-0 sm:border-r-0"
            style={{ animation: "copilotDrawerIn 180ms ease-out" }}
            onClick={(event) => event.stopPropagation()}
            role="dialog"
            aria-modal="true"
            aria-labelledby="report-copilot-title"
          >
            <div className="flex shrink-0 items-start justify-between gap-4 border-b border-line bg-card/95 p-4 sm:px-5 sm:py-4">
              <div className="min-w-0">
                <p className="font-mono text-xs font-semibold uppercase text-accent-dark">
                  Report Copilot
                </p>
                <h2 id="report-copilot-title" className="mt-1 text-xl font-semibold">
                  Ask About This Report
                </h2>
                <p className="mt-1 max-w-xl text-xs leading-5 text-muted">
                  Answers are grounded in this saved report snapshot, ranked news,
                  holding notes, and confidence audit.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setIsCopilotOpen(false)}
                className="grid size-9 shrink-0 cursor-pointer place-items-center rounded-full border border-line text-lg leading-none text-muted transition hover:border-accent/40 hover:text-foreground"
                aria-label="Close report copilot"
              >
                ×
              </button>
            </div>
            <div className="flex min-h-0 flex-1 flex-col overflow-hidden px-4 pb-2 pt-4 pr-5 sm:px-5 sm:pb-3 sm:pt-5 sm:pr-6">
              <ReportCopilotPanel
                reportId={reportId}
                suggestedQuestions={aiAnalysis?.suggested_questions ?? data.suggested_questions}
                variant="drawer"
                queuedQuestion={queuedCopilotQuestion}
                onQueuedQuestionConsumed={() => setQueuedCopilotQuestion(null)}
              />
            </div>
          </section>
        </div>
      ) : null}

      <style jsx global>{`
        @keyframes confidenceOverlayIn {
          from {
            opacity: 0;
          }
          to {
            opacity: 1;
          }
        }

        @keyframes confidencePanelIn {
          from {
            opacity: 0;
            transform: translateY(14px) scale(0.98);
          }
          to {
            opacity: 1;
            transform: translateY(0) scale(1);
          }
        }

        @keyframes copilotDrawerIn {
          from {
            opacity: 0;
            transform: translateY(18px);
          }
          to {
            opacity: 1;
            transform: translateY(0);
          }
        }

        @media (min-width: 640px) {
          @keyframes copilotDrawerIn {
            from {
              opacity: 0;
              transform: translateX(24px);
            }
            to {
              opacity: 1;
              transform: translateX(0);
            }
          }
        }

        @keyframes suggestionGlowShift {
          from {
            background-position: 0% 50%;
          }
          to {
            background-position: 100% 50%;
          }
        }

        .suggestion-glow {
          background:
            linear-gradient(var(--background), var(--background)) padding-box,
            linear-gradient(90deg, #14b8a6, #f59e0b, #ef4444, #8b5cf6, #14b8a6) border-box;
          background-size: 100% 100%, 240% 100%;
          box-shadow: 0 0 0 rgba(20, 184, 166, 0);
        }

        .suggestion-glow-active,
        .suggestion-glow:hover {
          animation: suggestionGlowShift 2.4s linear infinite;
          box-shadow: 0 0 18px rgba(20, 184, 166, 0.18), 0 0 26px rgba(245, 158, 11, 0.14);
        }
      `}</style>

      {tooltip ? (
        <div
          className="pointer-events-none fixed z-50 max-w-64 rounded-lg bg-foreground px-3 py-2 text-xs font-medium leading-5 text-card shadow-xl shadow-stone-900/20"
          style={{
            left: Math.min(tooltip.x + 14, window.innerWidth - 280),
            top: Math.max(12, tooltip.y + 14),
          }}
        >
          {tooltip.text}
        </div>
      ) : null}
    </main>
  );
}
