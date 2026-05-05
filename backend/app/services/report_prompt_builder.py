import json
from typing import Any

from app.services.ai.types import AIMessage
from app.services.report_validator import ai_report_json_schema


SYSTEM_PROMPT = """You are SignalDesk's portfolio risk analyst.

You write concise, source-grounded portfolio risk briefings for an authenticated user.
Your job is to explain the deterministic evidence provided by the backend. You must not invent
prices, forecasts, ratings, recommendations, citations, or market events that are not present in
the provided JSON.

Rules:
- Use only the supplied report context as evidence.
- Do not give buy/sell/hold advice or personalized investment instructions.
- Explain deterministic metrics; do not recalculate them or override their labels.
- Treat news sentiment fields as already computed evidence.
- When news sentiment evidence exists, connect ticker sentiment, relevance, holding weight,
  sentiment exposure, negative sentiment exposure, and news risk score to portfolio impact.
- If evidence is missing or limited, say that plainly in data_limitations or the relevant note.
- Avoid copy-paste repetition across sections, but the executive summary may restate the most
  important report findings so it works as a standalone summary.
- If report_context.news_items is non-empty, do not ignore news/sentiment evidence in the overall report.
- Use evidence IDs such as news_id values in evidence_used when the output schema allows it.
- Return valid JSON only. Do not wrap the JSON in Markdown.
"""


def _news_id(index: int) -> str:
    return f"news_{index + 1}"


def _news_tickers(item: dict[str, Any]) -> set[str]:
    tickers = {str(item.get("ticker", "")).upper()}
    for match in item.get("matched_tickers", []):
        ticker = match.get("ticker") if isinstance(match, dict) else None
        if ticker:
            tickers.add(str(ticker).upper())
    return {ticker for ticker in tickers if ticker}


def _normalized_report_context(report_json: dict[str, Any]) -> dict[str, Any]:
    risk = report_json.get("risk", {})
    portfolio = report_json.get("portfolio", {})
    news_impacts = report_json.get("news_impacts", [])
    holding_notes = report_json.get("holding_notes", [])

    news_items = []
    related_news_by_ticker: dict[str, list[str]] = {}
    for index, item in enumerate(news_impacts[:15]):
        news_id = _news_id(index)
        matched_tickers = sorted(_news_tickers(item))
        for ticker in matched_tickers:
            related_news_by_ticker.setdefault(ticker, []).append(news_id)
        news_items.append(
            {
                "news_id": news_id,
                "ticker": item.get("ticker"),
                "matched_tickers": matched_tickers,
                "title": item.get("title"),
                "source": item.get("source"),
                "source_url": item.get("url"),
                "published_at": item.get("published_at"),
                "provider_summary": item.get("summary"),
                "sentiment_label": item.get("sentiment_label"),
                "sentiment_score": item.get("sentiment_score"),
                "holding_weight": item.get("holding_weight"),
                "portfolio_relevance_score": item.get("portfolio_relevance_score"),
                "news_sentiment_exposure": item.get("news_sentiment_exposure"),
                "negative_sentiment_exposure": item.get("negative_sentiment_exposure"),
                "news_risk_score": item.get("news_risk_score"),
            }
        )

    holding_analysis_inputs = []
    for holding in holding_notes[:12]:
        ticker = str(holding.get("ticker", "")).upper()
        holding_analysis_inputs.append(
            {
                "ticker": holding.get("ticker"),
                "company_name": holding.get("company_name"),
                "sector": holding.get("sector"),
                "quantity": holding.get("quantity"),
                "average_cost": holding.get("average_cost"),
                "current_price": holding.get("current_price"),
                "market_value": holding.get("market_value"),
                "unrealized_pl": holding.get("unrealized_pl"),
                "unrealized_pl_pct": holding.get("unrealized_pl_pct"),
                "weight": holding.get("weight"),
                "recent_return": holding.get("recent_return"),
                "day_change_pct": holding.get("day_change_pct"),
                "price_source": holding.get("price_source"),
                "price_updated_at": holding.get("price_updated_at"),
                "deterministic_note": holding.get("note"),
                "related_news_ids": related_news_by_ticker.get(ticker, [])[:5],
            }
        )

    return {
        "schema_version": report_json.get("schema_version"),
        "generated_at": report_json.get("generated_at"),
        "portfolio": {
            "base_currency": portfolio.get("base_currency"),
            "summary": portfolio.get("summary"),
        },
        "risk": {
            "overall_label": risk.get("overall_label"),
            "drivers": risk.get("drivers", [])[:6],
            "sector_exposure": risk.get("sector_exposure", [])[:10],
            "data_warnings": risk.get("data_warnings", []),
        },
        "news_fetch": report_json.get("news_fetch", {}),
        "news_items": news_items,
        "holding_analysis_inputs": holding_analysis_inputs,
    }


def build_report_generation_messages(report_json: dict[str, Any]) -> list[AIMessage]:
    output_schema = ai_report_json_schema()
    compact_context = _normalized_report_context(report_json)
    user_prompt = {
        "task": "Generate the AI analysis sections for a SignalDesk Risk Analysis Report.",
        "output_contract": {
            "instructions": [
                "Return exactly one JSON object matching the provided JSON Schema.",
                "Executive summary: summarize the whole report, not only the largest ticker or latest news. It may repeat key report findings. Cover portfolio construction/concentration, the main deterministic risk metrics such as volatility or drawdown when available, material news/sentiment themes, and important data limitations. Keep it 4-7 sentences.",
                "Executive summary key_takeaways: provide 3-5 bullets that together cover concentration/diversification, risk metrics, news/sentiment if material, and data limitations if present. Do not make all takeaways about one ticker unless the provided evidence truly contains nothing else material.",
                "Risk driver explanations: explain the mechanics behind each deterministic driver. Mention news only when news_items directly reinforces that driver, such as concentration risk in a ticker with high-risk or negative-sentiment news.",
                "Use report_context.news_items for news impact explanations. Do not summarize the article again. The provider summary is already shown in the UI. Write only portfolio_impact in 1-3 sentences and at most 100 words.",
                "Each portfolio_impact must explain why the news matters to this portfolio and include one sentence about sentiment/ranking using holding weight, ticker relevance, sentiment exposure, negative sentiment exposure, or news risk score when available.",
                "Preserve each source_url exactly when a URL is supplied.",
                "Use report_context.holding_analysis_inputs for holding notes. Combine financial position data, recent return, portfolio weight, and only the news referenced by related_news_ids.",
                "For holding notes, do not use unrelated ticker news. If related_news_ids is empty, say the note is based on position/risk data only.",
                "Holding notes must include distinct note, bull_case, bear_case, key_risks, monitoring_point, and evidence_used. evidence_used should include 'holding_stats' and any related news_id values actually used.",
                "Client briefing: write a client-ready readout in plain English that covers the overall portfolio, not just the dominant holding. Include the top financial/risk issue, relevant risk metrics such as volatility/drawdown when available, any material news/sentiment issue, what could change the risk picture, and the next monitoring priority.",
                "Do not force a news/sentiment issue if news_items are weak, neutral, stale, or not material; say news evidence is limited instead.",
                "Client briefing must not include suggested questions, numbered questions, or new facts. It may briefly restate key findings, but must add practical monitoring context rather than copying the executive summary.",
                "Suggested questions: generate only questions the user could ask next. They must be answerable from this report context and must not introduce new claims.",
                "Do not use identical or near-identical sentences across sections.",
            ],
            "json_schema": output_schema,
        },
        "report_context": compact_context,
    }
    return [
        AIMessage(role="system", content=SYSTEM_PROMPT),
        AIMessage(role="user", content=json.dumps(user_prompt, default=str, separators=(",", ":"))),
    ]


def build_report_repair_messages(
    *,
    invalid_content: str,
    validation_error: str,
    report_json: dict[str, Any],
) -> list[AIMessage]:
    repair_prompt = {
        "task": "Repair the invalid AI report response into valid JSON.",
        "rules": [
            "Return valid JSON only.",
            "Do not add new facts beyond the supplied report context.",
            "Conform exactly to the JSON Schema.",
            "If a field cannot be supported, use cautious wording or data limitations.",
        ],
        "validation_error": validation_error,
        "json_schema": ai_report_json_schema(),
        "report_context": _normalized_report_context(report_json),
        "invalid_response": invalid_content[:12000],
    }
    return [
        AIMessage(role="system", content=SYSTEM_PROMPT),
        AIMessage(role="user", content=json.dumps(repair_prompt, default=str, separators=(",", ":"))),
    ]
