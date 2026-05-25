from typing import Any


def _limit_text(value: Any, limit: int = 700) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return text if len(text) <= limit else f"{text[: limit - 1].rstrip()}..."


def compact_report_context(report_json: dict[str, Any]) -> dict[str, Any]:
    portfolio = report_json.get("portfolio") if isinstance(report_json, dict) else {}
    risk = report_json.get("risk") if isinstance(report_json, dict) else {}
    ai_analysis = report_json.get("ai_analysis") if isinstance(report_json, dict) else {}
    ai_review = report_json.get("ai_review") if isinstance(report_json, dict) else {}

    summary = portfolio.get("summary") if isinstance(portfolio, dict) else {}
    holdings = portfolio.get("holdings") if isinstance(portfolio, dict) else []
    top_level_holding_notes = report_json.get("holding_notes", [])
    source_holdings = holdings if isinstance(holdings, list) and holdings else top_level_holding_notes

    compact_holdings = []
    for holding in source_holdings[:12] if isinstance(source_holdings, list) else []:
        if not isinstance(holding, dict):
            continue
        compact_holdings.append(
            {
                "ticker": holding.get("ticker"),
                "company_name": holding.get("company_name"),
                "sector": holding.get("sector"),
                "weight": holding.get("weight"),
                "market_value": holding.get("market_value"),
                "unrealized_pl": holding.get("unrealized_pl"),
                "unrealized_pl_pct": holding.get("unrealized_pl_pct"),
                "recent_return": holding.get("recent_return"),
            }
        )

    compact_news = []
    for item in report_json.get("news_impacts", [])[:12]:
        if not isinstance(item, dict):
            continue
        compact_news.append(
            {
                "news_id": item.get("news_id"),
                "ticker": item.get("ticker"),
                "title": item.get("title"),
                "url": item.get("url"),
                "source": item.get("source"),
                "published_at": item.get("published_at"),
                "summary": _limit_text(item.get("summary"), 500),
                "sentiment_label": item.get("sentiment_label"),
                "holding_weight": item.get("holding_weight"),
                "portfolio_relevance_score": item.get("portfolio_relevance_score"),
                "news_sentiment_exposure": item.get("news_sentiment_exposure"),
                "negative_sentiment_exposure": item.get("negative_sentiment_exposure"),
                "news_risk_score": item.get("news_risk_score"),
            }
        )

    executive_summary = ai_analysis.get("executive_summary") if isinstance(ai_analysis, dict) else {}
    ai_holding_notes = ai_analysis.get("holding_notes", []) if isinstance(ai_analysis, dict) else []
    holding_notes = ai_holding_notes if ai_holding_notes else top_level_holding_notes
    review_summary = None
    if isinstance(ai_review, dict):
        review_summary = {
            "confidence_score": ai_review.get("confidence_score"),
            "confidence_label": ai_review.get("confidence_label"),
            "summary": _limit_text(ai_review.get("summary"), 700),
            "skeptical_points": ai_review.get("skeptical_points", [])[:5],
            "missing_context": ai_review.get("missing_context", [])[:5],
        }

    return {
        "metadata": {
            "schema_version": report_json.get("schema_version"),
            "generated_at": report_json.get("generated_at"),
            "market_data_provider": report_json.get("market_data_provider"),
        },
        "portfolio": {
            "name": portfolio.get("name") if isinstance(portfolio, dict) else None,
            "summary": summary if isinstance(summary, dict) else {},
            "holdings": compact_holdings,
        },
        "risk": {
            "overall_label": risk.get("overall_label") if isinstance(risk, dict) else None,
            "drivers": risk.get("drivers", [])[:6] if isinstance(risk, dict) else [],
            "sector_exposure": risk.get("sector_exposure", []) if isinstance(risk, dict) else [],
            "data_warnings": risk.get("data_warnings", []) if isinstance(risk, dict) else [],
        },
        "executive_summary": executive_summary,
        "risk_driver_explanations": ai_analysis.get("risk_driver_explanations", [])[:6]
        if isinstance(ai_analysis, dict)
        else [],
        "news_impacts": compact_news,
        "news_impact_explanations": ai_analysis.get("news_impact_explanations", [])[:12]
        if isinstance(ai_analysis, dict)
        else [],
        "holding_notes": holding_notes[:12] if isinstance(holding_notes, list) else [],
        "client_briefing": _limit_text(
            ai_analysis.get("client_briefing") if isinstance(ai_analysis, dict) else report_json.get("client_briefing"),
            1400,
        ),
        "suggested_questions": (
            ai_analysis.get("suggested_questions")
            if isinstance(ai_analysis, dict)
            else report_json.get("suggested_questions", [])
        ),
        "ai_review": review_summary,
    }
