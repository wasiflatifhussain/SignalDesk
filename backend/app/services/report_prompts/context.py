from typing import Any


def _news_id(index: int) -> str:
    return f"news_{index + 1}"


def _news_tickers(item: dict[str, Any]) -> set[str]:
    tickers = {str(item.get("ticker", "")).upper()}
    for match in item.get("matched_tickers", []):
        ticker = match.get("ticker") if isinstance(match, dict) else None
        if ticker:
            tickers.add(str(ticker).upper())
    return {ticker for ticker in tickers if ticker}


def normalized_report_context(report_json: dict[str, Any]) -> dict[str, Any]:
    risk = report_json.get("risk", {})
    portfolio = report_json.get("portfolio", {})
    news_impacts = report_json.get("news_impacts", [])
    holding_notes = report_json.get("holding_notes", [])

    news_items = []
    related_news_by_ticker: dict[str, list[str]] = {}
    for index, item in enumerate(news_impacts[:15]):
        news_id = item.get("news_id") or _news_id(index)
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
