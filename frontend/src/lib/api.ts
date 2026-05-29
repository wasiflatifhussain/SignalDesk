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

export type ReportSource = {
  id: number;
  source_type: string;
  ticker: string | null;
  title: string | null;
  url: string | null;
  provider: string;
  published_at: string | null;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
};

export type ReportJson = {
  schema_version: string;
  generated_at: string;
  ai_analysis?: {
    executive_summary: {
      summary: string;
      key_takeaways: string[];
      risk_posture: string;
      data_limitations: string[];
    };
    risk_driver_explanations: Array<{
      driver_key: string;
      title: string;
      severity: string;
      explanation: string;
      supporting_evidence: string[];
    }>;
    news_impact_explanations: Array<{
      news_id?: string;
      ticker: string;
      title: string;
      source_url: string | null;
      article_summary?: string;
      portfolio_impact: string;
      sentiment_context?: string;
      evidence_metrics: string[];
    }>;
    holding_notes: Array<{
      ticker: string;
      note: string;
      bull_case: string;
      bear_case: string;
      key_risks: string[];
      monitoring_point?: string;
      evidence_used?: string[];
    }>;
    client_briefing: string;
    suggested_questions: string[];
  };
  ai_review?: {
    confidence_score: number;
    confidence_label: "low" | "moderate" | "high";
    summary: string;
    strengths: string[];
    skeptical_points: Array<{
      section: string;
      severity: "low" | "medium" | "high";
      claim_or_issue: string;
      reason: string;
      suggested_user_interpretation: string;
      evidence_reference: string | null;
    }>;
    unsupported_or_weak_claims: Array<{
      section: string;
      severity: "low" | "medium" | "high";
      claim_or_issue: string;
      reason: string;
      suggested_user_interpretation: string;
      evidence_reference: string | null;
    }>;
    missing_context: string[];
    follow_up_questions: string[];
  };
  ai_metadata?: {
    status?: string;
    provider?: string;
    model?: string;
    repair_model?: string;
    repair_attempted?: boolean;
    reason?: string;
    generated_at?: string;
    review?: {
      enabled?: boolean;
      status?: string;
      model?: string;
      confidence_score?: number;
      confidence_label?: string;
      skeptical_points_count?: number;
      unsupported_or_weak_claims_count?: number;
      reason?: string;
    };
  };
  portfolio: {
    id: number;
    name: string;
    base_currency: string;
    summary: PortfolioSummary;
  };
  risk: {
    overall_label: string;
    drivers: Array<{
      key: string;
      title: string;
      value: number | null;
      label: string;
      description: string;
      severity: number;
    }>;
    sector_exposure: SectorExposure[];
    data_warnings: string[];
  };
  news_fetch: {
    strategy: string;
    requested_tickers: string[];
    fetch_limit_per_ticker?: number;
    max_age_days?: number;
    min_articles_per_ticker?: number;
    max_per_ticker?: number;
    per_ticker_limit?: number;
    ranked_limit: number;
  };
  news_impacts: Array<{
    news_id?: string;
    ticker: string;
    title: string;
    url: string | null;
    source: string;
    published_at: string | null;
    summary: string | null;
    sentiment_label: string;
    sentiment_score: number;
    sentiment_exposure: number;
    relevance_score: number;
    portfolio_relevance_score: number;
    news_sentiment_exposure: number;
    negative_sentiment_exposure: number;
    news_risk_score: number;
    holding_weight: number;
    matched_tickers: Array<{
      ticker: string;
      relevance_score: number;
      sentiment_score: number;
      sentiment_label: string;
      holding_weight: number;
      sentiment_exposure: number;
    }>;
  }>;
  holding_notes: Array<{
    ticker: string;
    company_name: string | null;
    sector: string | null;
    quantity?: number;
    average_cost?: number;
    current_price?: number;
    price_source?: string;
    previous_close?: number | null;
    day_change_pct?: number | null;
    price_updated_at?: string | null;
    market_value: number;
    unrealized_pl?: number;
    unrealized_pl_pct?: number;
    weight: number;
    recent_return: number | null;
    note: string;
  }>;
  client_briefing: string;
  suggested_questions: string[];
};

export type Report = {
  id: number;
  portfolio_id: number;
  status: "pending" | "running" | "completed" | "failed";
  generated_at: string | null;
  market_data_provider: string;
  ai_provider: string | null;
  ai_model: string | null;
  report_json: ReportJson | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
  sources: ReportSource[];
};

export type ReportRunResponse = {
  report_id: number;
  status: Report["status"];
};

export type ReportListItem = {
  id: number;
  portfolio_id: number;
  portfolio_name: string;
  status: Report["status"];
  generated_at: string | null;
  created_at: string;
  updated_at: string;
  market_data_provider: string;
  ai_provider: string | null;
  ai_model: string | null;
  overall_risk_label: string | null;
  portfolio_value: number | null;
  news_count: number;
  error_message: string | null;
};

export type CopilotCitation = {
  type: "report_section" | "source" | string;
  label: string;
  section_id: string | null;
  url: string | null;
};

export type CopilotMessage = {
  id: number;
  report_id: number;
  conversation_id: number;
  role: "user" | "assistant";
  content: string;
  citations_json: CopilotCitation[] | null;
  confidence: "low" | "medium" | "high" | null;
  needs_more_data: boolean | null;
  model: string | null;
  error_message: string | null;
  created_at: string;
};

export type CopilotMode = "instant" | "thinking";

export type CopilotConversation = {
  id: number;
  report_id: number;
  summary: string | null;
  last_summarized_message_id: number | null;
  created_at: string;
  updated_at: string;
};

export type CopilotMessagesResponse = {
  conversation: CopilotConversation;
  messages: CopilotMessage[];
};

export type CopilotSendMessageResponse = {
  conversation: CopilotConversation;
  user_message: CopilotMessage;
  assistant_message: CopilotMessage;
};

export type HoldingPayload = {
  ticker: string;
  quantity: number;
  average_cost: number;
};

export type UsageLimitDetail = {
  code: "usage_limit_reached";
  message: string;
  action_type: string;
  scope: "user" | "global_ai" | "global_expensive" | string;
  limit: number | null;
  used: number;
  remaining: number | null;
  reset_at: string;
};

type ApiErrorBody = {
  detail?: string | UsageLimitDetail | { message?: string; code?: string };
};

export class ApiError extends Error {
  status: number;
  detail: ApiErrorBody["detail"] | null;

  constructor(message: string, status: number, detail: ApiErrorBody["detail"] | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function getApiErrorMessage(err: unknown, fallback: string): string {
  if (err instanceof ApiError) return err.message || fallback;
  if (err instanceof Error) return err.message || fallback;
  return fallback;
}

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
    let detail: ApiErrorBody["detail"] | null = null;
    try {
      const body = (await response.json()) as ApiErrorBody;
      detail = body.detail ?? null;
      if (typeof body.detail === "string") {
        message = body.detail;
      } else if (body.detail && typeof body.detail.message === "string") {
        message = body.detail.message;
      }
    } catch {
      // Keep the generic message when the backend does not return JSON.
    }
    throw new ApiError(message, response.status, detail);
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

export function runReport(): Promise<ReportRunResponse> {
  return request<ReportRunResponse>("/api/reports/run", {
    method: "POST",
  });
}

export function listReports(): Promise<ReportListItem[]> {
  return request<ReportListItem[]>("/api/reports", { cache: "no-store" });
}

export function getReport(reportId: string): Promise<Report> {
  return request<Report>(`/api/reports/${reportId}`, { cache: "no-store" });
}

export function getCopilotMessages(reportId: string): Promise<CopilotMessagesResponse> {
  return request<CopilotMessagesResponse>(`/api/reports/${reportId}/messages`, { cache: "no-store" });
}

export function sendCopilotMessage(
  reportId: string,
  message: string,
  mode: CopilotMode,
): Promise<CopilotSendMessageResponse> {
  return request<CopilotSendMessageResponse>(`/api/reports/${reportId}/messages`, {
    method: "POST",
    body: JSON.stringify({ message, mode }),
  });
}
