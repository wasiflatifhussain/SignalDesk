"use client";

import {
  FormEvent,
  ReactNode,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { toast } from "sonner";

import {
  createHolding,
  deleteHolding,
  getApiErrorMessage,
  getPortfolio,
  getRiskSnapshot,
  Holding,
  HoldingPayload,
  Portfolio,
  refreshMarketData,
  runReport,
  RiskMetric,
  RiskSnapshot,
  updateHolding,
} from "@/lib/api";
import { useRouter } from "next/navigation";
import { setLatestReportId } from "@/lib/latest-report";

const emptyForm: HoldingPayload = {
  ticker: "",
  quantity: 0,
  average_cost: 0,
};

const sampleHoldings: HoldingPayload[] = [
  { ticker: "NVDA", quantity: 5, average_cost: 850 },
  { ticker: "AAPL", quantity: 20, average_cost: 180 },
  { ticker: "JPM", quantity: 10, average_cost: 195 },
];

const tableHeaderCellClass = "px-3 py-3 lg:px-5 lg:py-3.5";
const tableCellClass = "border-t border-line/70 px-3 py-3 lg:px-5 lg:py-3.5";
const stickyTickerCellClass =
  "sticky left-0 z-10 border-r border-t border-line/70 bg-card px-3 py-3 font-mono font-semibold lg:px-5 lg:py-3.5";
const stickyActionCellClass =
  "sticky right-0 z-10 border-l border-t border-line/70 bg-card px-2.5 py-3 lg:px-4 lg:py-3.5";

const currencyFormatter = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 2,
});

const numberFormatter = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 4,
});

function formatCurrency(value: number): string {
  return currencyFormatter.format(value);
}

function formatPercent(value: number | null): string {
  if (value === null) return "-";
  return `${(value * 100).toFixed(2)}%`;
}

function formatSignedCurrency(value: number): string {
  const formatted = formatCurrency(Math.abs(value));
  return value >= 0 ? `+${formatted}` : `-${formatted}`;
}

function formatDateTime(value: string | null): string {
  if (!value) return "No live quote timestamp";
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function plClass(value: number | null): string {
  if (value !== null && value > 0) return "text-teal-700";
  if (value !== null && value < 0) return "text-red-700";
  return "text-muted";
}

function labelClass(label: string): string {
  if (label === "high") return "border-red-200 bg-red-50 text-red-800";
  if (label === "elevated")
    return "border-amber-200 bg-amber-50 text-amber-800";
  if (label === "moderate")
    return "border-yellow-200 bg-yellow-50 text-yellow-800";
  if (label === "low") return "border-teal-200 bg-teal-50 text-teal-800";
  return "border-line bg-stone-100 text-muted";
}

function formatRiskMetric(
  metric: RiskMetric,
  kind: "percent" | "plain" = "percent",
): string {
  if (metric.value === null) return "Not enough data";
  return kind === "percent"
    ? formatPercent(metric.value)
    : `${metric.value.toFixed(2)}`;
}

function topHoldingTicker(snapshot: RiskSnapshot): string | null {
  return snapshot.holding_risk[0]?.ticker ?? null;
}

function topThreeTickers(snapshot: RiskSnapshot): string {
  const tickers = snapshot.holding_risk
    .slice(0, 3)
    .map((holding) => holding.ticker);
  return tickers.length > 0 ? tickers.join(", ") : "Not enough holdings";
}

function overallRiskHelp(snapshot: RiskSnapshot | null): string {
  if (!snapshot) {
    return "Overall risk is unavailable until the portfolio has enough market data.";
  }

  const drivers = [
    ["largest position", snapshot.top_holding_concentration.label],
    ["top 3 positions", snapshot.top_three_concentration.label],
    ["volatility", snapshot.annualized_volatility.label],
    ["max drawdown", snapshot.maximum_drawdown.label],
  ].filter(([, label]) => label === snapshot.overall_label);

  const driverText =
    drivers.length > 0
      ? `Main driver: ${drivers.map(([name]) => name).join(", ")}.`
      : "Based on concentration, volatility, and drawdown checks.";

  return `${driverText} Run a Risk Analysis Report or ask the Copilot for deeper context.`;
}

function sourceLabel(source: string): string {
  return source === "manual_fallback" ? "Stored price" : "Alpha Vantage";
}

function toastMessage(message: string): string {
  if (
    message.includes("1 request per second") ||
    message.includes("25 requests per day")
  ) {
    return "Market data is busy. Please try again later.";
  }
  if (message.length > 180) {
    return `${message.slice(0, 177)}...`;
  }
  return message;
}

function errorMessage(err: unknown, fallback: string): string {
  return toastMessage(getApiErrorMessage(err, fallback));
}

export function PortfolioWorkspace() {
  const router = useRouter();
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [form, setForm] = useState<HoldingPayload>(emptyForm);
  const [editingHolding, setEditingHolding] = useState<Holding | null>(null);
  const [editForm, setEditForm] = useState<Omit<HoldingPayload, "ticker">>({
    quantity: 0,
    average_cost: 0,
  });
  const [isLoading, setIsLoading] = useState(true);
  const [portfolioError, setPortfolioError] = useState<string | null>(null);
  const [riskSnapshot, setRiskSnapshot] = useState<RiskSnapshot | null>(null);
  const [isRiskLoading, setIsRiskLoading] = useState(true);
  const [riskError, setRiskError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isRunningReport, setIsRunningReport] = useState(false);
  const [isReportModalOpen, setIsReportModalOpen] = useState(false);
  const reportModalOpenRef = useRef(false);

  const sortedHoldings = useMemo(
    () =>
      [...(portfolio?.holdings ?? [])].sort(
        (a, b) => b.market_value - a.market_value,
      ),
    [portfolio],
  );

  const applyPortfolio = useCallback((nextPortfolio: Portfolio) => {
    setPortfolio(nextPortfolio);
  }, []);

  const loadRiskSnapshot = useCallback(async () => {
    setIsRiskLoading(true);
    setRiskError(null);
    try {
      setRiskSnapshot(await getRiskSnapshot());
    } catch (err) {
      const message = errorMessage(err, "Unable to load risk snapshot.");
      setRiskError(message);
      setRiskSnapshot(null);
      toast.error(message);
    } finally {
      setIsRiskLoading(false);
    }
  }, []);

  const loadPortfolio = useCallback(async () => {
    setIsLoading(true);
    setPortfolioError(null);
    try {
      applyPortfolio(await getPortfolio());
      await loadRiskSnapshot();
    } catch (err) {
      const message = errorMessage(err, "Unable to load portfolio.");
      setPortfolioError(message);
      toast.error(message);
    } finally {
      setIsLoading(false);
    }
  }, [applyPortfolio, loadRiskSnapshot]);

  useEffect(() => {
    // Initial client-side load for the portfolio workspace API state.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadPortfolio();
  }, [loadPortfolio]);

  function updateForm(field: keyof HoldingPayload, value: string) {
    setForm((current) => ({
      ...current,
      [field]:
        field === "ticker"
          ? value.toUpperCase()
          : value === ""
            ? null
            : Number(value),
    }));
  }

  function updateEditForm(field: keyof Omit<HoldingPayload, "ticker">, value: string) {
    setEditForm((current) => ({
      ...current,
      [field]: value === "" ? null : Number(value),
    }));
  }

  function startEdit(holding: Holding) {
    setEditingHolding(holding);
    setEditForm({
      quantity: holding.quantity,
      average_cost: holding.average_cost,
    });
  }

  function resetForm() {
    setForm(emptyForm);
  }

  function closeEditModal() {
    setEditingHolding(null);
    setEditForm({ quantity: 0, average_cost: 0 });
  }

  async function submitHolding(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!form.ticker.trim()) {
      toast.error("Ticker is required.");
      return;
    }

    if (form.quantity <= 0 || form.average_cost <= 0) {
      toast.error("Quantity and average cost must be greater than zero.");
      return;
    }

    setIsSaving(true);
    try {
      const payload = {
        quantity: form.quantity,
        average_cost: form.average_cost,
      };
      const nextPortfolio = await createHolding({ ticker: form.ticker, ...payload });
      applyPortfolio(nextPortfolio);
      if (nextPortfolio.market_data_message) {
        toast.info(toastMessage(nextPortfolio.market_data_message));
      } else {
        toast.success("Holding added.");
      }
      void loadRiskSnapshot();
      resetForm();
    } catch (err) {
      toast.error(errorMessage(err, "Unable to save holding."));
    } finally {
      setIsSaving(false);
    }
  }

  async function submitEditHolding(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!editingHolding) return;

    if (editForm.quantity <= 0 || editForm.average_cost <= 0) {
      toast.error("Quantity and average cost must be greater than zero.");
      return;
    }

    setIsSaving(true);
    try {
      const nextPortfolio = await updateHolding(editingHolding.id, editForm);
      applyPortfolio(nextPortfolio);
      if (nextPortfolio.market_data_message) {
        toast.info(toastMessage(nextPortfolio.market_data_message));
      } else {
        toast.success("Holding updated.");
      }
      void loadRiskSnapshot();
      closeEditModal();
    } catch (err) {
      toast.error(errorMessage(err, "Unable to update holding."));
    } finally {
      setIsSaving(false);
    }
  }

  async function removeHolding(holdingId: number) {
    setIsSaving(true);
    try {
      applyPortfolio(await deleteHolding(holdingId));
      void loadRiskSnapshot();
      toast.success("Holding deleted.");
      if (editingHolding?.id === holdingId) closeEditModal();
    } catch (err) {
      toast.error(errorMessage(err, "Unable to delete holding."));
    } finally {
      setIsSaving(false);
    }
  }

  async function addSampleHoldings() {
    setIsSaving(true);
    try {
      let nextPortfolio = portfolio;
      const added: string[] = [];
      const skipped: string[] = [];
      const failed: string[] = [];
      for (const holding of sampleHoldings) {
        if (
          nextPortfolio?.holdings.some((item) => item.ticker === holding.ticker)
        ) {
          skipped.push(holding.ticker);
          continue;
        }

        try {
          nextPortfolio = await createHolding(holding);
          added.push(holding.ticker);
        } catch (err) {
          failed.push(`${holding.ticker}: ${errorMessage(err, "market data unavailable")}`);
        }
      }
      if (nextPortfolio) {
        applyPortfolio(nextPortfolio);
        void loadRiskSnapshot();
      }
      if (added.length > 0) {
        toast.success(`Added sample holdings: ${added.join(", ")}.`);
      }
      if (skipped.length > 0 && added.length === 0 && failed.length === 0) {
        toast.info("Sample holdings are already in your portfolio.");
      }
      if (failed.length > 0) {
        toast.warning(`Some sample holdings could not be added. ${failed.join(" ")}`);
      }
    } catch (err) {
      toast.error(errorMessage(err, "Unable to add sample holdings."));
    } finally {
      setIsSaving(false);
    }
  }

  async function refreshAllMarketData() {
    setIsRefreshing(true);
    try {
      const nextPortfolio = await refreshMarketData();
      applyPortfolio(nextPortfolio);
      void loadRiskSnapshot();
      if (nextPortfolio.market_data_message) {
        toast.warning(toastMessage(nextPortfolio.market_data_message));
      } else {
        toast.success("Portfolio updated.");
      }
    } catch (err) {
      toast.error(errorMessage(err, "Unable to refresh market data."));
    } finally {
      setIsRefreshing(false);
    }
  }

  async function runPortfolioReport() {
    setIsRunningReport(true);
    setIsReportModalOpen(true);
    reportModalOpenRef.current = true;
    try {
      const result = await runReport();
      setLatestReportId(result.report_id);
      if (result.status === "failed") {
        toast.error("Report generation failed. Open the report to review the failure details.", {
          action: {
            label: "Open",
            onClick: () => router.push(`/reports/${result.report_id}`),
          },
        });
        return;
      }
      toast.success("Risk analysis report is ready.", {
        action: {
          label: "Open",
          onClick: () => router.push(`/reports/${result.report_id}`),
        },
      });
      if (reportModalOpenRef.current) {
        router.push(`/reports/${result.report_id}`);
      }
    } catch (err) {
      toast.error(errorMessage(err, "Unable to run report."));
    } finally {
      setIsRunningReport(false);
      setIsReportModalOpen(false);
      reportModalOpenRef.current = false;
    }
  }

  function closeReportModal() {
    setIsReportModalOpen(false);
    reportModalOpenRef.current = false;
  }

  return (
    <div className="space-y-8">
      {isRunningReport && isReportModalOpen ? (
        <div className="fixed inset-0 z-50 flex h-[100dvh] min-h-screen w-screen items-end justify-center bg-stone-950/45 px-3 py-3 backdrop-blur-sm sm:items-center sm:px-4">
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="report-generation-title"
            className="max-h-[92vh] w-full max-w-md overflow-y-auto rounded-[1.25rem] border border-line bg-card p-5 shadow-2xl shadow-stone-950/20 sm:rounded-[1.5rem] sm:p-6"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="font-mono text-xs font-semibold uppercase text-accent-dark">
                  Report generation
                </p>
                <h2 id="report-generation-title" className="mt-3 text-2xl font-semibold">
                  Building your risk report
                </h2>
              </div>
              <button
                type="button"
                onClick={closeReportModal}
                aria-label="Close report progress dialog"
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-line text-lg leading-none text-muted hover:border-accent hover:text-foreground"
              >
                ×
              </button>
            </div>
            <div className="mt-6 flex items-center gap-4">
              <div className="h-10 w-10 shrink-0 animate-spin rounded-full border-4 border-line border-t-accent" />
              <p className="text-sm leading-6 text-muted">
                This can take a little while because SignalDesk is fetching evidence, running risk
                checks, and asking the AI model to write a structured analysis.
              </p>
            </div>
            <p className="mt-5 rounded-xl border border-line bg-background/70 p-3 text-xs leading-5 text-muted">
              Keep this open and you will be redirected when it is ready. Close it and we will notify
              you with a toast; the Reports link will open the reports list.
            </p>
          </section>
        </div>
      ) : null}
      {editingHolding ? (
        <div
          className="fixed inset-0 z-50 flex h-[100dvh] min-h-screen w-screen items-end justify-center bg-stone-950/45 px-3 py-3 backdrop-blur-sm sm:items-center sm:px-4"
          onClick={closeEditModal}
        >
          <form
            onSubmit={submitEditHolding}
            onClick={(event) => event.stopPropagation()}
            role="dialog"
            aria-modal="true"
            aria-labelledby="edit-holding-title"
            className="max-h-[92vh] w-full max-w-md overflow-y-auto rounded-[1.25rem] border border-line bg-card p-5 shadow-2xl shadow-stone-950/20 sm:rounded-[1.5rem] sm:p-6"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="font-mono text-xs font-semibold uppercase text-accent-dark">
                  Edit holding
                </p>
                <h2 id="edit-holding-title" className="mt-3 text-2xl font-semibold">
                  {editingHolding.ticker}
                </h2>
                <p className="mt-2 text-sm leading-6 text-muted">
                  Update quantity and average cost. Ticker identity stays locked to preserve the
                  holding record and market-data history.
                </p>
              </div>
              <button
                type="button"
                onClick={closeEditModal}
                aria-label="Close edit holding dialog"
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-line text-lg leading-none text-muted hover:border-accent hover:text-foreground"
              >
                ×
              </button>
            </div>

            <div className="mt-6 grid gap-4">
              <Field
                label="Ticker"
                help="Ticker cannot be changed while editing. Delete and re-add the holding if the ticker is wrong."
              >
                <input
                  value={editingHolding.ticker}
                  disabled
                  className="field-input uppercase disabled:cursor-not-allowed disabled:bg-stone-100"
                />
              </Field>
              <Field
                label="Quantity"
                help="How many shares or units the portfolio owns."
              >
                <input
                  type="number"
                  min="0"
                  step="any"
                  value={editForm.quantity || ""}
                  onChange={(event) => updateEditForm("quantity", event.target.value)}
                  placeholder="20"
                  className="field-input"
                />
              </Field>
              <Field
                label="Average Cost / Share"
                help="The average purchase price per share from the user's brokerage or portfolio statement. It is used to calculate unrealized P/L."
              >
                <input
                  type="number"
                  min="0"
                  step="any"
                  value={editForm.average_cost || ""}
                  onChange={(event) => updateEditForm("average_cost", event.target.value)}
                  placeholder="180"
                  className="field-input"
                />
              </Field>
            </div>

            <div className="mt-6 flex flex-col gap-3 sm:flex-row">
              <button
                type="submit"
                disabled={isSaving}
                className="rounded-full bg-accent px-5 py-3 text-center font-semibold text-white hover:bg-accent-dark disabled:cursor-not-allowed disabled:opacity-60"
              >
                Save changes
              </button>
              <button
                type="button"
                onClick={closeEditModal}
                disabled={isSaving}
                className="rounded-full border border-line px-5 py-3 text-center font-semibold hover:border-accent disabled:cursor-not-allowed disabled:opacity-60"
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      ) : null}

      {portfolioError && !portfolio ? (
        <InlineError
          title="Portfolio could not be loaded"
          message={portfolioError}
          actionLabel="Retry"
          onAction={() => void loadPortfolio()}
        />
      ) : (
        <>
      {portfolioError ? (
        <InlineError
          title="Portfolio refresh failed"
          message={portfolioError}
          actionLabel="Retry"
          onAction={() => void loadPortfolio()}
        />
      ) : null}

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <SummaryCard
          label="Total Value"
          value={portfolio ? formatCurrency(portfolio.summary.total_value) : "Loading"}
          isLoading={isLoading && !portfolio}
        />
        <SummaryCard
          label="Unrealized P/L"
          value={
            portfolio
              ? formatSignedCurrency(portfolio.summary.total_unrealized_pl)
              : "Loading"
          }
          detail={portfolio ? formatPercent(portfolio.summary.total_unrealized_pl_pct) : undefined}
          valueClass={portfolio ? plClass(portfolio.summary.total_unrealized_pl) : "text-muted"}
          isLoading={isLoading && !portfolio}
        />
        <SummaryCard
          label="Holdings"
          value={portfolio ? `${portfolio.summary.holdings_count}` : "Loading"}
          isLoading={isLoading && !portfolio}
        />
        <SummaryCard
          label="Largest Holding"
          value={portfolio ? (portfolio.summary.largest_holding_ticker ?? "-") : "Loading"}
          detail={portfolio ? formatPercent(portfolio.summary.largest_holding_weight) : undefined}
          isLoading={isLoading && !portfolio}
        />
      </section>

      <section className="grid items-start gap-6 lg:grid-cols-[0.85fr_1.15fr]">
        <form
          onSubmit={submitHolding}
          className="rounded-[1.75rem] border border-line bg-card/90 p-5 shadow-xl shadow-stone-900/10 sm:p-6 lg:h-[34rem]"
        >
          <p className="font-mono text-xs font-semibold uppercase tracking-[0.24em] text-muted">
            Alpha Vantage ready
          </p>
          <h2 className="mt-3 text-2xl font-semibold">
            Add holding
          </h2>
          <p className="mt-2 text-sm leading-6 text-muted">
            Enter what you own. SignalDesk fetches current price data from Alpha
            Vantage before a holding can be added to the portfolio.
          </p>

          <div className="mt-6 grid gap-4">
            <Field
              label="Ticker"
              help="The stock symbol, such as AAPL for Apple or NVDA for Nvidia."
            >
              <input
                value={form.ticker}
                onChange={(event) => updateForm("ticker", event.target.value)}
                placeholder="AAPL"
                className="field-input uppercase"
              />
            </Field>
            <Field
              label="Quantity"
              help="How many shares or units the portfolio owns."
            >
              <input
                type="number"
                min="0"
                step="any"
                value={form.quantity || ""}
                onChange={(event) => updateForm("quantity", event.target.value)}
                placeholder="20"
                className="field-input"
              />
            </Field>
            <Field
              label="Average Cost / Share"
              help="The average purchase price per share from the user's brokerage or portfolio statement. It is used to calculate unrealized P/L."
            >
              <input
                type="number"
                min="0"
                step="any"
                value={form.average_cost || ""}
                onChange={(event) =>
                  updateForm("average_cost", event.target.value)
                }
                placeholder="180"
                className="field-input"
              />
            </Field>
          </div>

          <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
            <button
              type="submit"
              disabled={isSaving}
              className="rounded-full bg-accent px-5 py-3 text-center font-semibold text-white hover:bg-accent-dark disabled:cursor-not-allowed disabled:opacity-60"
            >
              Add holding
            </button>
            <button
              type="button"
              onClick={addSampleHoldings}
              disabled={isSaving}
              className="rounded-full border border-line px-5 py-3 text-center font-semibold hover:border-accent disabled:cursor-not-allowed disabled:opacity-60"
            >
              Add sample holdings
            </button>
          </div>
        </form>

        <section className="flex min-h-0 flex-col overflow-hidden rounded-[1.75rem] border border-line bg-card/90 p-5 shadow-xl shadow-stone-900/10 sm:p-6 lg:h-[34rem]">
          <div className="shrink-0 border-b border-line pb-5">
            <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
              <div>
                <p className="font-mono text-xs font-semibold uppercase tracking-[0.24em] text-muted">
                  Allocation
                </p>
                <h2 className="mt-3 text-2xl font-semibold">Holding weights</h2>
              </div>
              <div className="flex flex-col gap-2 sm:flex-row">
                <button
                  type="button"
                  onClick={() => void loadPortfolio()}
                  className="rounded-full border border-line px-4 py-2 text-center text-sm font-semibold hover:border-accent"
                >
                  Reload
                </button>
                <button
                  type="button"
                  onClick={refreshAllMarketData}
                  disabled={isRefreshing || sortedHoldings.length === 0}
                  className="rounded-full bg-stone-900 px-4 py-2 text-center text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {isRefreshing ? "Refreshing..." : "Refresh Market Data"}
                </button>
              </div>
            </div>
          </div>

          {isLoading ? (
            <div className="flex min-h-0 flex-1 items-center py-8 text-muted">
              Loading portfolio...
            </div>
          ) : sortedHoldings.length === 0 ? (
            <div className="flex min-h-0 flex-1 items-center py-8 text-muted">
              Add holdings to see allocation and portfolio metrics.
            </div>
          ) : (
            <div className="mt-5 min-h-0 flex-1 space-y-4 overflow-y-auto pr-2">
              {sortedHoldings.map((holding) => (
                <div key={holding.id}>
                  <div className="mb-2 flex justify-between text-sm">
                    <span className="font-semibold">{holding.ticker}</span>
                    <span className="font-mono text-muted">
                      {formatPercent(holding.weight)}
                    </span>
                  </div>
                  <div className="h-3 overflow-hidden rounded-full bg-stone-200">
                    <div
                      className="h-full rounded-full bg-accent"
                      style={{ width: `${Math.max(holding.weight * 100, 2)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </section>

      <RiskSnapshotPanel
        snapshot={riskSnapshot}
        isLoading={isRiskLoading}
        error={riskError}
        onRetry={() => void loadRiskSnapshot()}
      />

      <section className="relative overflow-visible rounded-[1.75rem] border border-line bg-card/90 shadow-xl shadow-stone-900/10">
        <div className="relative z-30 flex flex-col justify-between gap-3 border-b border-line bg-card/90 p-5 sm:flex-row sm:items-end sm:p-6">
          <div>
            <p className="font-mono text-xs font-semibold uppercase tracking-[0.24em] text-muted">
              Holdings table
            </p>
            <h2 className="mt-3 text-2xl font-semibold">
              {portfolio?.name ?? "Portfolio"}
            </h2>
          </div>
          <div
            className="group relative w-full sm:w-auto"
            title={isRunningReport ? "One report generation is already processing." : undefined}
          >
            <button
              type="button"
              onClick={() => void runPortfolioReport()}
              disabled={(portfolio?.holdings.length ?? 0) === 0 || isRunningReport}
              aria-busy={isRunningReport}
              className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-stone-900 px-5 py-3 text-center font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
            >
              {isRunningReport ? (
                <>
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
                  Creating Report...
                </>
              ) : (
                "Run Portfolio Risk Analysis"
              )}
            </button>
            {isRunningReport ? (
              <div className="pointer-events-none absolute right-0 top-full z-50 mt-2 hidden w-64 rounded-xl bg-foreground px-3 py-2 text-xs font-medium leading-5 text-card shadow-xl shadow-stone-900/20 group-hover:block group-focus-within:block">
                One report generation is already processing. You can close the modal and keep working.
              </div>
            ) : null}
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[860px] border-separate border-spacing-0 text-left text-xs sm:text-sm lg:min-w-[980px]">
            <thead className="bg-stone-100/70 text-[11px] uppercase tracking-[0.14em] text-muted sm:text-xs sm:tracking-[0.16em]">
              <tr>
                <th className="sticky left-0 z-20 border-r border-line bg-stone-100 px-3 py-3 lg:px-5 lg:py-3.5">
                  Ticker
                </th>
                <th className={tableHeaderCellClass}>Company</th>
                <th className={tableHeaderCellClass}>Sector</th>
                <th className={`${tableHeaderCellClass} text-right`}>Qty</th>
                <th className={`${tableHeaderCellClass} text-right`}>
                  Avg Cost
                </th>
                <th className={`${tableHeaderCellClass} text-right`}>
                  Current Price
                </th>
                <th className={`${tableHeaderCellClass} text-right`}>
                  Day Chg
                </th>
                <th className={`${tableHeaderCellClass} text-right`}>
                  Market Value
                </th>
                <th className={`${tableHeaderCellClass} text-right`}>P/L</th>
                <th className={`${tableHeaderCellClass} text-right`}>
                  Weight
                </th>
                <th className="sticky right-0 z-20 w-[3.75rem] border-l border-line bg-stone-100 px-2.5 py-3 text-center lg:w-20 lg:px-4 lg:py-3.5">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody>
              {sortedHoldings.length === 0 ? (
                <tr>
                  <td
                    colSpan={11}
                    className="px-6 py-12 text-center text-muted"
                  >
                    No holdings yet. Add one manually or load the sample
                    portfolio.
                  </td>
                </tr>
              ) : (
                sortedHoldings.map((holding) => (
                  <tr
                    key={holding.id}
                    className="border-t border-line/70 align-top"
                  >
                    <td className={stickyTickerCellClass}>
                      {holding.ticker}
                    </td>
                    <td className={`${tableCellClass} text-muted`}>
                      {holding.company_name ?? "-"}
                    </td>
                    <td className={`${tableCellClass} text-muted`}>
                      {holding.sector ?? "-"}
                    </td>
                    <td className={`${tableCellClass} text-right`}>
                      {numberFormatter.format(holding.quantity)}
                    </td>
                    <td className={`${tableCellClass} text-right`}>
                      {formatCurrency(holding.average_cost)}
                    </td>
                    <td className={`${tableCellClass} text-right`}>
                      <div className="font-semibold">
                        {formatCurrency(holding.current_price)}
                      </div>
                      <div className="mt-1 font-mono text-[11px] uppercase tracking-[0.12em] text-muted">
                        {sourceLabel(holding.price_source)}
                      </div>
                      <div className="mt-1 text-xs text-muted">
                        {formatDateTime(holding.price_updated_at)}
                      </div>
                    </td>
                    <td
                      className={`${tableCellClass} text-right font-mono ${plClass(holding.day_change_pct)}`}
                    >
                      {formatPercent(holding.day_change_pct)}
                    </td>
                    <td className={`${tableCellClass} text-right font-semibold`}>
                      {formatCurrency(holding.market_value)}
                    </td>
                    <td
                      className={`${tableCellClass} text-right font-semibold ${plClass(holding.unrealized_pl)}`}
                    >
                      {formatSignedCurrency(holding.unrealized_pl)}
                      <span className="ml-2 font-mono text-xs">
                        {formatPercent(holding.unrealized_pl_pct)}
                      </span>
                    </td>
                    <td className={`${tableCellClass} text-right font-mono`}>
                      {formatPercent(holding.weight)}
                    </td>
                    <td className={stickyActionCellClass}>
                      <div className="flex flex-col items-center gap-1.5 lg:gap-2">
                        <button
                          type="button"
                          onClick={() => startEdit(holding)}
                          aria-label={`Edit ${holding.ticker}`}
                          title={`Edit ${holding.ticker}`}
                          className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-line text-foreground hover:border-accent hover:bg-teal-50"
                        >
                          <EditIcon />
                        </button>
                        <button
                          type="button"
                          onClick={() => void removeHolding(holding.id)}
                          aria-label={`Delete ${holding.ticker}`}
                          title={`Delete ${holding.ticker}`}
                          className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-red-200 text-red-700 hover:bg-red-50"
                        >
                          <TrashIcon />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
        </>
      )}
    </div>
  );
}

function InlineError({
  title,
  message,
  actionLabel,
  onAction,
}: {
  title: string;
  message: string;
  actionLabel: string;
  onAction: () => void;
}) {
  return (
    <section className="rounded-[1.25rem] border border-red-200 bg-red-50 p-5 text-red-950 shadow-lg shadow-stone-900/5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="font-semibold">{title}</h2>
          <p className="mt-2 text-sm leading-6 text-red-900">{message}</p>
        </div>
        <button
          type="button"
          onClick={onAction}
          className="shrink-0 rounded-full border border-red-300 bg-white/70 px-4 py-2 text-sm font-semibold text-red-900 hover:bg-white"
        >
          {actionLabel}
        </button>
      </div>
    </section>
  );
}

function RiskSnapshotPanel({
  snapshot,
  isLoading,
  error,
  onRetry,
}: {
  snapshot: RiskSnapshot | null;
  isLoading: boolean;
  error: string | null;
  onRetry: () => void;
}) {
  const metrics = snapshot
    ? [
        {
          title: "Largest Position",
          metric: snapshot.top_holding_concentration,
          detail: topHoldingTicker(snapshot) ?? "No holdings yet",
        },
        {
          title: "Top 3 Positions",
          metric: snapshot.top_three_concentration,
          detail: topThreeTickers(snapshot),
        },
        {
          title: "Volatility",
          metric: snapshot.annualized_volatility,
          detail: `${snapshot.lookback_days}-day annualized estimate`,
          help: "Volatility estimates how much the portfolio value has moved day to day, annualized from recent stored price history.",
        },
        {
          title: "Max Drawdown",
          metric: snapshot.maximum_drawdown,
          detail: `${snapshot.lookback_days}-day peak-to-trough decline`,
          help: "Maximum drawdown is the largest decline from a recent portfolio peak to a later low over the measured window.",
        },
      ]
    : [];

  return (
    <section className="rounded-[1.75rem] border border-line bg-card/90 p-5 shadow-xl shadow-stone-900/10 sm:p-6">
      <div className="flex flex-col justify-between gap-3 border-b border-line pb-5 sm:flex-row sm:items-end">
        <div>
          <p className="font-mono text-xs font-semibold uppercase tracking-[0.24em] text-muted">
            Risk Snapshot
          </p>
          <h2 className="mt-3 text-2xl font-semibold">
            Deterministic portfolio risk
          </h2>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-muted">
            Concentration, sector exposure, volatility, and drawdown calculated
            from portfolio holdings and stored market data.
          </p>
        </div>
        <div className="flex w-fit items-center gap-2">
          <span
            className={`rounded-full border px-3 py-1.5 text-sm font-semibold capitalize ${
              snapshot
                ? labelClass(snapshot.overall_label)
                : labelClass("unavailable")
            }`}
          >
            {isLoading
              ? "Loading"
              : `Overall: ${snapshot?.overall_label ?? "Unavailable"}`}
          </span>
          <span
            className="info-dot"
            tabIndex={0}
            aria-label={overallRiskHelp(snapshot)}
            data-tooltip={overallRiskHelp(snapshot)}
          >
            i
          </span>
        </div>
      </div>

      {isLoading ? (
        <div className="py-10 text-muted">Calculating risk snapshot...</div>
      ) : error ? (
        <div className="py-10">
          <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-red-950">
            <p className="font-semibold">Unable to load risk snapshot.</p>
            <p className="mt-2 text-sm leading-6 text-red-900">{error}</p>
            <button
              type="button"
              onClick={onRetry}
              className="mt-4 rounded-full border border-red-300 bg-white/70 px-4 py-2 text-sm font-semibold text-red-900 hover:bg-white"
            >
              Retry risk snapshot
            </button>
          </div>
        </div>
      ) : !snapshot ? (
        <div className="py-10 text-muted">Risk snapshot is unavailable.</div>
      ) : (
        <div className="mt-6 grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
          <div className="grid gap-4 sm:grid-cols-2">
            {metrics.map(({ title, metric, detail, help }) => (
              <div
                key={title}
                className="rounded-2xl border border-line bg-stone-50/60 p-4"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="text-sm font-semibold text-muted">
                        {title}
                      </p>
                      {help ? (
                        <span
                          className="info-dot"
                          tabIndex={0}
                          aria-label={help}
                          data-tooltip={help}
                        >
                          i
                        </span>
                      ) : null}
                    </div>
                    <p className="mt-2 text-2xl font-semibold tracking-[-0.04em]">
                      {formatRiskMetric(metric)}
                    </p>
                    <p className="mt-1 text-xs font-semibold text-muted">
                      {detail}
                    </p>
                  </div>
                  <span
                    className={`rounded-full border px-2.5 py-1 text-xs font-semibold capitalize ${labelClass(
                      metric.label,
                    )}`}
                  >
                    {metric.label}
                  </span>
                </div>
                <p className="mt-3 text-xs leading-5 text-muted">
                  {metric.description}
                </p>
              </div>
            ))}
          </div>

          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-1">
            <div className="rounded-2xl border border-line bg-stone-50/60 p-4">
              <p className="text-sm font-semibold text-muted">
                Sector Exposure
              </p>
              <div className="mt-4 max-h-[7.75rem] space-y-3 overflow-y-auto pr-2">
                {snapshot.sector_exposure.length === 0 ? (
                  <p className="text-sm text-muted">No sector data yet.</p>
                ) : (
                  snapshot.sector_exposure.map((sector) => (
                    <div key={sector.sector}>
                      <div className="mb-1 flex justify-between gap-3 text-sm">
                        <span className="font-semibold">{sector.sector}</span>
                        <span className="font-mono text-muted">
                          {formatPercent(sector.weight)}
                        </span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-stone-200">
                        <div
                          className="h-full rounded-full bg-accent"
                          style={{
                            width: `${Math.max(sector.weight * 100, 2)}%`,
                          }}
                        />
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="rounded-2xl border border-line bg-stone-50/60 p-4">
              <p className="text-sm font-semibold text-muted">
                Worst Recent Holding
              </p>
              {snapshot.worst_recent_holding ? (
                <div className="mt-3">
                  <div className="flex items-end justify-between gap-3">
                    <span className="font-mono text-2xl font-semibold">
                      {snapshot.worst_recent_holding.ticker}
                    </span>
                    <span
                      className={plClass(
                        snapshot.worst_recent_holding.recent_return,
                      )}
                    >
                      {formatPercent(
                        snapshot.worst_recent_holding.recent_return,
                      )}
                    </span>
                  </div>
                  <p className="mt-2 text-xs leading-5 text-muted">
                    Recent return over the available {snapshot.lookback_days}
                    -day window.
                  </p>
                </div>
              ) : (
                <p className="mt-3 text-sm text-muted">
                  Not enough holding history yet.
                </p>
              )}
            </div>
          </div>

          {snapshot.data_warnings.length > 0 ? (
            <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-900 xl:col-span-2">
              <p className="font-semibold">Data coverage note</p>
              <p className="mt-1">
                {snapshot.data_warnings.slice(0, 3).join(" ")}
              </p>
            </div>
          ) : null}
        </div>
      )}
    </section>
  );
}

function EditIcon() {
  return (
    <svg aria-hidden="true" className="h-4 w-4" viewBox="0 0 24 24" fill="none">
      <path
        d="M4.75 19.25h4.1L19.1 9a2.05 2.05 0 0 0 0-2.9L17.9 4.9a2.05 2.05 0 0 0-2.9 0L4.75 15.15v4.1Z"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.8"
      />
      <path
        d="m13.75 6.15 4.1 4.1"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.8"
      />
    </svg>
  );
}

function TrashIcon() {
  return (
    <svg aria-hidden="true" className="h-4 w-4" viewBox="0 0 24 24" fill="none">
      <path
        d="M5 7.25h14M9.75 7.25V5.9c0-.64.51-1.15 1.15-1.15h2.2c.64 0 1.15.51 1.15 1.15v1.35m2.5 0-.55 10.9a1.9 1.9 0 0 1-1.9 1.8H9.7a1.9 1.9 0 0 1-1.9-1.8l-.55-10.9"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.8"
      />
      <path
        d="M10.75 11v5M13.25 11v5"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="1.8"
      />
    </svg>
  );
}

function SummaryCard({
  label,
  value,
  detail,
  valueClass = "text-foreground",
  isLoading = false,
}: {
  label: string;
  value: string;
  detail?: string;
  valueClass?: string;
  isLoading?: boolean;
}) {
  return (
    <div className="rounded-[1.5rem] border border-line bg-card/90 p-5 shadow-lg shadow-stone-900/5">
      <p className="font-mono text-xs font-semibold uppercase tracking-[0.2em] text-muted">
        {label}
      </p>
      {isLoading ? (
        <div className="mt-4 h-8 w-32 animate-pulse rounded-full bg-stone-200/80" />
      ) : (
        <div
          className={`mt-3 break-words text-3xl font-semibold tracking-[-0.04em] ${valueClass}`}
        >
          {value}
        </div>
      )}
      {detail ? (
        <p className="mt-1 font-mono text-sm text-muted">{detail}</p>
      ) : null}
    </div>
  );
}

function Field({
  label,
  help,
  children,
}: {
  label: string;
  help: string;
  children: ReactNode;
}) {
  return (
    <label className="grid gap-2 text-sm font-semibold text-foreground">
      <span className="flex items-center gap-2">
        {label}
        <span
          className="info-dot"
          tabIndex={0}
          aria-label={help}
          data-tooltip={help}
        >
          i
        </span>
      </span>
      {children}
    </label>
  );
}
