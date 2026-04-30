"use client";

import {
  FormEvent,
  ReactNode,
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";
import { toast } from "sonner";

import {
  createHolding,
  deleteHolding,
  getPortfolio,
  Holding,
  HoldingPayload,
  Portfolio,
  refreshMarketData,
  updateHolding,
} from "@/lib/api";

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

function sourceLabel(source: string): string {
  return source === "manual_fallback" ? "Stored price" : "Alpha Vantage";
}

function toastMessage(message: string): string {
  if (
    message.includes("1 request per second") ||
    message.includes("25 requests per day")
  ) {
    return "Alpha Vantage rate limit reached. Try again later or use cached data.";
  }
  if (message.length > 180) {
    return `${message.slice(0, 177)}...`;
  }
  return message;
}

function errorMessage(err: unknown, fallback: string): string {
  return toastMessage(err instanceof Error ? err.message : fallback);
}

export function PortfolioWorkspace() {
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [form, setForm] = useState<HoldingPayload>(emptyForm);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);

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

  const loadPortfolio = useCallback(async () => {
    setIsLoading(true);
    try {
      applyPortfolio(await getPortfolio());
    } catch (err) {
      toast.error(errorMessage(err, "Unable to load portfolio."));
    } finally {
      setIsLoading(false);
    }
  }, [applyPortfolio]);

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

  function startEdit(holding: Holding) {
    setEditingId(holding.id);
    setForm({
      ticker: holding.ticker,
      quantity: holding.quantity,
      average_cost: holding.average_cost,
    });
  }

  function resetForm() {
    setEditingId(null);
    setForm(emptyForm);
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
      const nextPortfolio = editingId
        ? await updateHolding(editingId, payload)
        : await createHolding({ ticker: form.ticker, ...payload });
      applyPortfolio(nextPortfolio);
      if (nextPortfolio.market_data_message) {
        toast.warning(toastMessage(nextPortfolio.market_data_message));
      } else {
        toast.success(
          editingId
            ? "Holding updated."
            : "Holding added with Alpha Vantage price data.",
        );
      }
      resetForm();
    } catch (err) {
      toast.error(errorMessage(err, "Unable to save holding."));
    } finally {
      setIsSaving(false);
    }
  }

  async function removeHolding(holdingId: number) {
    setIsSaving(true);
    try {
      applyPortfolio(await deleteHolding(holdingId));
      toast.success("Holding deleted.");
      if (editingId === holdingId) resetForm();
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
      for (const holding of sampleHoldings) {
        if (
          nextPortfolio?.holdings.some((item) => item.ticker === holding.ticker)
        )
          continue;
        nextPortfolio = await createHolding(holding);
      }
      if (nextPortfolio) {
        applyPortfolio(nextPortfolio);
        toast.success("Sample portfolio added.");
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
      if (nextPortfolio.market_data_message) {
        toast.warning(toastMessage(nextPortfolio.market_data_message));
      } else {
        toast.success("Market data refreshed.");
      }
    } catch (err) {
      toast.error(errorMessage(err, "Unable to refresh market data."));
    } finally {
      setIsRefreshing(false);
    }
  }

  return (
    <div className="space-y-8">
      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <SummaryCard
          label="Total Value"
          value={formatCurrency(portfolio?.summary.total_value ?? 0)}
        />
        <SummaryCard
          label="Unrealized P/L"
          value={formatSignedCurrency(
            portfolio?.summary.total_unrealized_pl ?? 0,
          )}
          detail={formatPercent(
            portfolio?.summary.total_unrealized_pl_pct ?? 0,
          )}
          valueClass={plClass(portfolio?.summary.total_unrealized_pl ?? 0)}
        />
        <SummaryCard
          label="Holdings"
          value={`${portfolio?.summary.holdings_count ?? 0}`}
        />
        <SummaryCard
          label="Largest Holding"
          value={portfolio?.summary.largest_holding_ticker ?? "-"}
          detail={formatPercent(portfolio?.summary.largest_holding_weight ?? 0)}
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
            {editingId ? "Edit holding" : "Add holding"}
          </h2>
          <p className="mt-2 text-sm leading-6 text-muted">
            Enter what you own. SignalDesk fetches current price data from Alpha
            Vantage before a holding can be added to the demo portfolio.
          </p>

          <div className="mt-6 grid gap-4">
            <Field
              label="Ticker"
              help="The stock symbol, such as AAPL for Apple or NVDA for Nvidia."
            >
              <input
                value={form.ticker}
                onChange={(event) => updateForm("ticker", event.target.value)}
                disabled={editingId !== null}
                placeholder="AAPL"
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
              {editingId ? "Save changes" : "Add holding"}
            </button>
            {editingId ? (
              <button
                type="button"
                onClick={resetForm}
                className="rounded-full border border-line px-5 py-3 text-center font-semibold hover:border-accent"
              >
                Cancel
              </button>
            ) : (
              <button
                type="button"
                onClick={addSampleHoldings}
                disabled={isSaving}
                className="rounded-full border border-line px-5 py-3 text-center font-semibold hover:border-accent disabled:cursor-not-allowed disabled:opacity-60"
              >
                Add sample portfolio
              </button>
            )}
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

      <section className="overflow-hidden rounded-[1.75rem] border border-line bg-card/90 shadow-xl shadow-stone-900/10">
        <div className="flex flex-col justify-between gap-3 border-b border-line p-5 sm:flex-row sm:items-end sm:p-6">
          <div>
            <p className="font-mono text-xs font-semibold uppercase tracking-[0.24em] text-muted">
              Holdings table
            </p>
            <h2 className="mt-3 text-2xl font-semibold">
              {portfolio?.name ?? "Demo Portfolio"}
            </h2>
          </div>
          <button
            type="button"
            disabled={(portfolio?.holdings.length ?? 0) === 0}
            className="rounded-full bg-stone-900 px-5 py-3 text-center font-semibold text-white opacity-50 sm:w-auto"
            title="Reports begin in Phase 4"
          >
            Run Portfolio Risk Analysis
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[980px] border-separate border-spacing-0 text-left text-sm">
            <thead className="bg-stone-100/70 text-xs uppercase tracking-[0.16em] text-muted">
              <tr>
                <th className="sticky left-0 z-20 border-r border-line bg-stone-100 px-5 py-3.5">
                  Ticker
                </th>
                <th className="px-5 py-3.5">Company</th>
                <th className="px-5 py-3.5">Sector</th>
                <th className="px-5 py-3.5 text-right">Qty</th>
                <th className="px-5 py-3.5 text-right">Avg Cost</th>
                <th className="px-5 py-3.5 text-right">Current Price</th>
                <th className="px-5 py-3.5 text-right">Day Chg</th>
                <th className="px-5 py-3.5 text-right">Market Value</th>
                <th className="px-5 py-3.5 text-right">P/L</th>
                <th className="px-5 py-3.5 text-right">Weight</th>
                <th className="sticky right-0 z-20 border-l border-line bg-stone-100 px-5 py-3.5 text-right">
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
                    No holdings yet. Add one manually or seed the sample
                    portfolio.
                  </td>
                </tr>
              ) : (
                sortedHoldings.map((holding) => (
                  <tr
                    key={holding.id}
                    className="border-t border-line/70 align-top"
                  >
                    <td className="sticky left-0 z-10 border-r border-t border-line/70 bg-card px-5 py-3.5 font-mono font-semibold">
                      {holding.ticker}
                    </td>
                    <td className="border-t border-line/70 px-5 py-3.5 text-muted">
                      {holding.company_name ?? "-"}
                    </td>
                    <td className="border-t border-line/70 px-5 py-3.5 text-muted">
                      {holding.sector ?? "-"}
                    </td>
                    <td className="border-t border-line/70 px-5 py-3.5 text-right">
                      {numberFormatter.format(holding.quantity)}
                    </td>
                    <td className="border-t border-line/70 px-5 py-3.5 text-right">
                      {formatCurrency(holding.average_cost)}
                    </td>
                    <td className="border-t border-line/70 px-5 py-3.5 text-right">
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
                      className={`border-t border-line/70 px-5 py-3.5 text-right font-mono ${plClass(holding.day_change_pct)}`}
                    >
                      {formatPercent(holding.day_change_pct)}
                    </td>
                    <td className="border-t border-line/70 px-5 py-3.5 text-right font-semibold">
                      {formatCurrency(holding.market_value)}
                    </td>
                    <td
                      className={`border-t border-line/70 px-5 py-3.5 text-right font-semibold ${plClass(holding.unrealized_pl)}`}
                    >
                      {formatSignedCurrency(holding.unrealized_pl)}
                      <span className="ml-2 font-mono text-xs">
                        {formatPercent(holding.unrealized_pl_pct)}
                      </span>
                    </td>
                    <td className="border-t border-line/70 px-5 py-3.5 text-right font-mono">
                      {formatPercent(holding.weight)}
                    </td>
                    <td className="sticky right-0 z-10 border-l border-t border-line/70 bg-card px-5 py-3.5">
                      <div className="flex justify-end gap-2">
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
    </div>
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
}: {
  label: string;
  value: string;
  detail?: string;
  valueClass?: string;
}) {
  return (
    <div className="rounded-[1.5rem] border border-line bg-card/90 p-5 shadow-lg shadow-stone-900/5">
      <p className="font-mono text-xs font-semibold uppercase tracking-[0.2em] text-muted">
        {label}
      </p>
      <div
        className={`mt-3 text-3xl font-semibold tracking-[-0.04em] ${valueClass}`}
      >
        {value}
      </div>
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
