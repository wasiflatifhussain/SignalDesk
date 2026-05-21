from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Portfolio
from app.services import market_data
from app.services.news_fetcher import fetch_portfolio_news
from app.services.news_ranker import rank_news
from app.services.portfolio_calculator import build_portfolio_response
from app.services.risk_metrics import build_risk_snapshot
from app.services.risk_scoring import build_risk_drivers


def _to_float(value: Decimal | int | float | None) -> float | None:
    return float(value) if value is not None else None


def _holding_weights(portfolio_response: dict[str, Any]) -> dict[str, Decimal]:
    weights = {}
    for holding in portfolio_response["holdings"]:
        weights[holding["ticker"]] = Decimal(str(holding["weight"]))
    return weights


def _top_news_tickers(holding_weights: dict[str, Decimal], max_tickers: int) -> list[str]:
    return [
        ticker
        for ticker, _ in sorted(holding_weights.items(), key=lambda item: item[1], reverse=True)[
            :max_tickers
        ]
    ]


def _holding_notes(
    portfolio_response: dict[str, Any],
    risk_snapshot: dict[str, Any],
) -> list[dict[str, Any]]:
    recent_returns = {
        row["ticker"]: row["recent_return"] for row in risk_snapshot.get("holding_risk", [])
    }
    notes = []
    for holding in portfolio_response["holdings"]:
        recent_return = recent_returns.get(holding["ticker"])
        if recent_return is None:
            note = "Price history is incomplete, so recent-return context is unavailable."
        elif recent_return < 0:
            note = "Recent return is negative over the available price-history window."
        else:
            note = "Recent return is positive over the available price-history window."
        notes.append(
            {
                "ticker": holding["ticker"],
                "company_name": holding["company_name"],
                "sector": holding["sector"],
                "quantity": holding["quantity"],
                "average_cost": holding["average_cost"],
                "current_price": holding["current_price"],
                "price_source": holding["price_source"],
                "previous_close": holding["previous_close"],
                "day_change_pct": holding["day_change_pct"],
                "price_updated_at": (
                    holding["price_updated_at"].isoformat() if holding["price_updated_at"] else None
                ),
                "market_value": holding["market_value"],
                "unrealized_pl": holding["unrealized_pl"],
                "unrealized_pl_pct": holding["unrealized_pl_pct"],
                "weight": holding["weight"],
                "recent_return": recent_return,
                "note": note,
            }
        )
    return sorted(notes, key=lambda item: item["weight"], reverse=True)


def _news_impacts(news_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    impacts = []
    for index, item in enumerate(news_items):
        primary_match = item["matched_tickers"][0]
        impacts.append(
            {
                "news_id": f"news_{index + 1}",
                "ticker": primary_match["ticker"],
                "title": item["title"],
                "url": item["url"],
                "source": item["source"],
                "published_at": item["published_at"].isoformat() if item["published_at"] else None,
                "summary": item["summary"],
                "sentiment_label": primary_match["sentiment_label"],
                "sentiment_score": primary_match["sentiment_score"],
                "sentiment_exposure": primary_match["sentiment_exposure"],
                "relevance_score": item["relevance_score"],
                "portfolio_relevance_score": item["portfolio_relevance_score"],
                "news_sentiment_exposure": item["news_sentiment_exposure"],
                "negative_sentiment_exposure": item["negative_sentiment_exposure"],
                "news_risk_score": item["news_risk_score"],
                "holding_weight": primary_match["holding_weight"],
                "matched_tickers": item["matched_tickers"],
            }
        )
    return impacts


def build_report_context(db: Session, portfolio: Portfolio) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    tickers = [holding.ticker for holding in portfolio.holdings]
    quotes = market_data.get_quotes(db, tickers)
    profiles = market_data.get_profiles(db, tickers)
    portfolio_response = build_portfolio_response(portfolio, quotes, profiles)
    risk_snapshot = build_risk_snapshot(db, portfolio)
    holding_weights = _holding_weights(portfolio_response)
    settings = get_settings()
    news_tickers = _top_news_tickers(holding_weights, settings.report_news_max_tickers)
    news, news_warnings = fetch_portfolio_news(
        db,
        news_tickers,
        fetch_limit=settings.news_fetch_limit_per_ticker,
        max_age_days=settings.news_max_age_days,
        min_articles_per_ticker=settings.news_min_articles_per_ticker,
    )
    ranked_news = rank_news(
        news,
        holding_weights,
        limit=settings.report_news_ranked_limit,
        max_per_ticker=settings.report_news_max_per_ticker,
    )
    risk_drivers = build_risk_drivers(risk_snapshot)
    generated_at = datetime.now(timezone.utc)

    report_json = {
        "schema_version": "phase_5_deterministic_v1",
        "generated_at": generated_at.isoformat(),
        "portfolio": {
            "id": portfolio.id,
            "name": portfolio.name,
            "base_currency": portfolio.base_currency,
            "summary": portfolio_response["summary"],
        },
        "risk": {
            "overall_label": risk_snapshot["overall_label"],
            "drivers": risk_drivers,
            "sector_exposure": risk_snapshot["sector_exposure"],
            "data_warnings": sorted(set(risk_snapshot["data_warnings"] + news_warnings)),
        },
        "news_fetch": {
            "strategy": "db_cached_per_top_weighted_ticker",
            "requested_tickers": news_tickers,
            "fetch_limit_per_ticker": settings.news_fetch_limit_per_ticker,
            "max_age_days": settings.news_max_age_days,
            "min_articles_per_ticker": settings.news_min_articles_per_ticker,
            "max_per_ticker": settings.report_news_max_per_ticker,
            "ranked_limit": settings.report_news_ranked_limit,
        },
        "news_impacts": _news_impacts(ranked_news),
        "holding_notes": _holding_notes(portfolio_response, risk_snapshot),
        "client_briefing": (
            "AI narrative generation begins in Phase 6. This deterministic briefing summarizes "
            "portfolio concentration, available historical risk metrics, and ranked market news."
        ),
        "suggested_questions": [
            "Which holdings are driving the highest portfolio risk?",
            "Which recent news items are most relevant to my largest positions?",
            "Where is market data incomplete or stale?",
        ],
    }

    sources = []
    for item in ranked_news:
        primary_ticker = item["matched_tickers"][0]["ticker"] if item["matched_tickers"] else None
        sources.append(
            {
                "source_type": "news",
                "ticker": primary_ticker,
                "title": item["title"],
                "url": item["url"],
                "provider": settings.market_data_provider,
                "published_at": item["published_at"],
                "metadata_json": {
                    "overall_sentiment_label": item["overall_sentiment_label"],
                    "overall_sentiment_score": item["overall_sentiment_score"],
                    "relevance_score": item["relevance_score"],
                    "portfolio_relevance_score": item["portfolio_relevance_score"],
                    "news_sentiment_exposure": item["news_sentiment_exposure"],
                    "negative_sentiment_exposure": item["negative_sentiment_exposure"],
                    "news_risk_score": item["news_risk_score"],
                    "query_ticker": item["query_ticker"],
                    "matched_tickers": item["matched_tickers"],
                },
            }
        )

    sources.append(
        {
            "source_type": "market_data",
            "ticker": None,
            "title": "Portfolio holdings, quotes, company profiles, and risk snapshot",
            "url": None,
            "provider": settings.market_data_provider,
            "published_at": generated_at,
            "metadata_json": {
                "tickers": tickers,
                "news_requested_tickers": news_tickers,
                "portfolio_value": _to_float(Decimal(str(portfolio_response["summary"]["total_value"]))),
                "overall_risk_label": risk_snapshot["overall_label"],
            },
        }
    )
    return report_json, sources
