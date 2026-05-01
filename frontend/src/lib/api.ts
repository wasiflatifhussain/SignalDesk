import { getAccessToken } from "@/lib/auth";

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export type HealthResponse = {
  status: string;
  service: string;
  env: string;
};

export type Holding = {
  id: number;
  ticker: string;
  company_name: string | null;
  sector: string | null;
  quantity: number;
  average_cost: number;
  mock_current_price: number;
  current_price: number;
  price_source: string;
  previous_close: number | null;
  day_change_pct: number | null;
  price_updated_at: string | null;
  market_value: number;
  unrealized_pl: number;
  unrealized_pl_pct: number;
  weight: number;
  created_at: string;
  updated_at: string;
};

export type PortfolioSummary = {
  total_value: number;
  total_unrealized_pl: number;
  total_unrealized_pl_pct: number;
  holdings_count: number;
  largest_holding_ticker: string | null;
  largest_holding_weight: number;
};

export type Portfolio = {
  id: number;
  name: string;
  base_currency: string;
  summary: PortfolioSummary;
  holdings: Holding[];
  market_data_message: string | null;
};

export type RiskMetric = {
  value: number | null;
  label: string;
  description: string;
};

export type SectorExposure = {
  sector: string;
  market_value: number;
  weight: number;
};

export type HoldingRiskContribution = {
  ticker: string;
  market_value: number;
  weight: number;
  recent_return: number | null;
};

export type RiskSnapshot = {
  portfolio_id: number;
  as_of_date: string;
  lookback_days: number;
  overall_label: string;
  top_holding_concentration: RiskMetric;
  top_three_concentration: RiskMetric;
  annualized_volatility: RiskMetric;
  maximum_drawdown: RiskMetric;
  worst_recent_holding: HoldingRiskContribution | null;
  sector_exposure: SectorExposure[];
  holding_risk: HoldingRiskContribution[];
  data_warnings: string[];
};

export type HoldingPayload = {
  ticker: string;
  quantity: number;
  average_cost: number;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = await getAccessToken();

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
  });

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string };
      message = body.detail ?? message;
    } catch {
      // Keep the generic message when the backend does not return JSON.
    }
    throw new Error(message);
  }

  return (await response.json()) as T;
}

export async function getHealth(): Promise<HealthResponse | null> {
  try {
    return await request<HealthResponse>("/health", { cache: "no-store" });
  } catch {
    return null;
  }
}

export function getPortfolio(): Promise<Portfolio> {
  return request<Portfolio>("/api/portfolio", { cache: "no-store" });
}

export function getRiskSnapshot(): Promise<RiskSnapshot> {
  return request<RiskSnapshot>("/api/portfolio/risk-snapshot", { cache: "no-store" });
}

export function createHolding(payload: HoldingPayload): Promise<Portfolio> {
  return request<Portfolio>("/api/holdings", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateHolding(
  holdingId: number,
  payload: Omit<HoldingPayload, "ticker">,
): Promise<Portfolio> {
  return request<Portfolio>(`/api/holdings/${holdingId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteHolding(holdingId: number): Promise<Portfolio> {
  return request<Portfolio>(`/api/holdings/${holdingId}`, {
    method: "DELETE",
  });
}

export function refreshMarketData(): Promise<Portfolio> {
  return request<Portfolio>("/api/market/refresh", {
    method: "POST",
  });
}
