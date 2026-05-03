from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any


def _decimal(value: object, default: Decimal = Decimal("0")) -> Decimal:
    if value is None:
        return default
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return default


def _recency_score(published_at: datetime | None) -> Decimal:
    if published_at is None:
        return Decimal("0.25")
    age_hours = max(
        Decimal("0"),
        Decimal(str((datetime.now(timezone.utc) - published_at).total_seconds() / 3600)),
    )
    if age_hours <= 24:
        return Decimal("1")
    if age_hours <= 72:
        return Decimal("0.75")
    if age_hours <= 168:
        return Decimal("0.45")
    return Decimal("0.2")


def rank_news(
    articles: list[dict[str, Any]],
    holding_weights: dict[str, Decimal],
    limit: int = 8,
    max_per_ticker: int | None = None,
) -> list[dict[str, Any]]:
    ranked = []
    seen_urls: set[str] = set()

    for article in articles:
        url = article.get("url")
        if isinstance(url, str) and url in seen_urls:
            continue
        if isinstance(url, str):
            seen_urls.add(url)

        ticker_rows = []
        portfolio_relevance = Decimal("0")
        weighted_sentiment_exposure = Decimal("0")
        negative_sentiment_exposure = Decimal("0")
        for row in article.get("ticker_sentiment", []):
            ticker = str(row.get("ticker", "")).upper()
            if ticker not in holding_weights:
                continue
            relevance = _decimal(row.get("relevance_score"))
            sentiment = _decimal(row.get("ticker_sentiment_score"))
            weighted_relevance = relevance * holding_weights[ticker]
            sentiment_exposure = sentiment * relevance * holding_weights[ticker]
            portfolio_relevance += weighted_relevance
            weighted_sentiment_exposure += sentiment_exposure
            if sentiment_exposure < 0:
                negative_sentiment_exposure += abs(sentiment_exposure)
            ticker_rows.append(
                {
                    "ticker": ticker,
                    "relevance_score": float(relevance),
                    "sentiment_score": float(sentiment),
                    "sentiment_label": row.get("ticker_sentiment_label") or article.get("overall_sentiment_label"),
                    "holding_weight": float(holding_weights[ticker]),
                    "sentiment_exposure": float(sentiment_exposure),
                }
            )

        if not ticker_rows:
            continue

        sentiment_magnitude = abs(weighted_sentiment_exposure)
        recency = _recency_score(article.get("published_at"))
        news_risk_score = portfolio_relevance + (negative_sentiment_exposure * Decimal("2")) + (recency * Decimal("0.2"))
        score = portfolio_relevance + (sentiment_magnitude * Decimal("0.5")) + (recency * Decimal("0.2"))
        ranked.append(
            {
                "title": article.get("title") or "Untitled market news",
                "url": url,
                "summary": article.get("summary"),
                "source": article.get("source") or "Alpha Vantage",
                "published_at": article.get("published_at"),
                "overall_sentiment_score": float(_decimal(article.get("overall_sentiment_score"))),
                "overall_sentiment_label": article.get("overall_sentiment_label") or "Neutral",
                "matched_tickers": ticker_rows,
                "relevance_score": float(score),
                "portfolio_relevance_score": float(portfolio_relevance),
                "news_sentiment_exposure": float(weighted_sentiment_exposure),
                "negative_sentiment_exposure": float(negative_sentiment_exposure),
                "news_risk_score": float(news_risk_score),
                "query_ticker": article.get("query_ticker"),
                "raw_response": article.get("raw_response"),
            }
        )

    sorted_items = sorted(ranked, key=lambda item: item["relevance_score"], reverse=True)
    if max_per_ticker is None:
        return sorted_items[:limit]

    capped_items = []
    ticker_counts: dict[str, int] = {}
    for item in sorted_items:
        primary_ticker = str(
            item.get("query_ticker") or item["matched_tickers"][0]["ticker"]
        ).upper()
        ticker_counts[primary_ticker] = ticker_counts.get(primary_ticker, 0) + 1
        if ticker_counts[primary_ticker] > max_per_ticker:
            continue
        capped_items.append(item)
        if len(capped_items) >= limit:
            break

    return capped_items
