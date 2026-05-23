from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.logging import get_logger
from app.models import NewsArticle, NewsArticleTicker
from app.services.providers import ProviderError, get_market_data_provider

logger = get_logger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _decimal(value: object) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _fresh_cutoff(max_age_days: int) -> datetime:
    return _now() - timedelta(days=max_age_days)


def _db_articles_for_ticker(
    db: Session,
    provider_name: str,
    ticker: str,
    max_age_days: int,
    limit: int,
    fresh_only: bool = True,
) -> list[NewsArticle]:
    statement = (
        select(NewsArticle)
        .join(NewsArticleTicker)
        .options(selectinload(NewsArticle.tickers))
        .where(NewsArticle.provider == provider_name, NewsArticleTicker.ticker == ticker)
        .order_by(NewsArticle.published_at.desc().nullslast(), NewsArticle.fetched_at.desc())
        .limit(limit)
    )
    if fresh_only:
        statement = statement.where(NewsArticle.fetched_at >= _fresh_cutoff(max_age_days))
    return list(db.scalars(statement).unique().all())


def _article_to_dict(article: NewsArticle, query_ticker: str) -> dict[str, Any]:
    return {
        "title": article.title,
        "url": article.url,
        "summary": article.summary,
        "source": article.source,
        "published_at": article.published_at,
        "overall_sentiment_score": article.overall_sentiment_score,
        "overall_sentiment_label": article.overall_sentiment_label,
        "ticker_sentiment": [
            {
                "ticker": row.ticker,
                "relevance_score": row.relevance_score,
                "ticker_sentiment_score": row.sentiment_score,
                "ticker_sentiment_label": row.sentiment_label,
            }
            for row in article.tickers
        ],
        "query_ticker": query_ticker,
        "raw_response": article.raw_response,
    }


def _upsert_article(
    db: Session,
    provider_name: str,
    article_data: dict[str, Any],
) -> NewsArticle | None:
    url = article_data.get("url")
    title = article_data.get("title")
    if not isinstance(url, str) or not url:
        return None
    if not isinstance(title, str) or not title:
        return None

    article = db.scalar(
        select(NewsArticle).where(NewsArticle.provider == provider_name, NewsArticle.url == url)
    )
    if article is None:
        article = NewsArticle(provider=provider_name, url=url, title=title)
        db.add(article)
        db.flush()

    article.title = title
    article.summary = article_data.get("summary")
    article.source = article_data.get("source")
    article.published_at = article_data.get("published_at")
    article.overall_sentiment_score = _decimal(article_data.get("overall_sentiment_score"))
    article.overall_sentiment_label = article_data.get("overall_sentiment_label")
    article.raw_response = article_data.get("raw_response")
    article.fetched_at = _now()

    for row in article_data.get("ticker_sentiment", []):
        ticker = str(row.get("ticker", "")).upper()
        if not ticker:
            continue
        article_ticker = db.scalar(
            select(NewsArticleTicker).where(
                NewsArticleTicker.article_id == article.id,
                NewsArticleTicker.ticker == ticker,
            )
        )
        if article_ticker is None:
            article_ticker = NewsArticleTicker(article_id=article.id, ticker=ticker)
            db.add(article_ticker)
            db.flush()

        article_ticker.relevance_score = _decimal(row.get("relevance_score"))
        article_ticker.sentiment_score = _decimal(row.get("ticker_sentiment_score"))
        article_ticker.sentiment_label = row.get("ticker_sentiment_label")
        article_ticker.raw_ticker_sentiment = row

    return article


def _refresh_ticker_news(
    db: Session,
    provider_name: str,
    ticker: str,
    fetch_limit: int,
) -> tuple[int, str | None]:
    provider = get_market_data_provider()
    try:
        logger.info(
            "Refreshing news ticker=%s provider=%s fetch_limit=%s",
            ticker,
            provider.name,
            fetch_limit,
        )
        articles = provider.get_news_sentiment([ticker], limit=fetch_limit)
    except ProviderError as exc:
        logger.warning("News refresh failed ticker=%s provider=%s code=%s", ticker, provider.name, exc.code)
        return 0, f"{ticker} news refresh failed because {exc}"

    stored = 0
    for article_data in articles:
        if _upsert_article(db, provider_name, article_data) is not None:
            stored += 1
    db.commit()
    logger.info("News refreshed ticker=%s stored=%s provider=%s", ticker, stored, provider.name)
    return stored, None


def fetch_portfolio_news(
    db: Session,
    tickers: list[str],
    fetch_limit: int,
    max_age_days: int,
    min_articles_per_ticker: int,
) -> tuple[list[dict[str, Any]], list[str]]:
    articles: list[dict[str, Any]] = []
    warnings: list[str] = []
    seen_urls: set[str] = set()
    provider_name = get_market_data_provider().name
    logger.info(
        "Fetching portfolio news tickers=%s provider=%s max_age_days=%s min_articles=%s",
        ",".join(tickers),
        provider_name,
        max_age_days,
        min_articles_per_ticker,
    )

    for ticker in tickers:
        symbol = ticker.upper()
        db_articles = _db_articles_for_ticker(
            db,
            provider_name,
            symbol,
            max_age_days=max_age_days,
            limit=fetch_limit,
            fresh_only=True,
        )

        if len(db_articles) < min_articles_per_ticker:
            logger.info(
                "Insufficient fresh cached news ticker=%s cached=%s required=%s",
                symbol,
                len(db_articles),
                min_articles_per_ticker,
            )
            _, warning = _refresh_ticker_news(db, provider_name, symbol, fetch_limit)
            if warning:
                stale_articles = _db_articles_for_ticker(
                    db,
                    provider_name,
                    symbol,
                    max_age_days=max_age_days,
                    limit=fetch_limit,
                    fresh_only=False,
                )
                if stale_articles:
                    logger.warning("Using stale cached news ticker=%s stale_count=%s", symbol, len(stale_articles))
                    warnings.append(f"{warning}; using cached news for {symbol}.")
                    db_articles = stale_articles
                else:
                    logger.warning("No cached news fallback ticker=%s", symbol)
                    warnings.append(warning)
                    continue
            else:
                db_articles = _db_articles_for_ticker(
                    db,
                    provider_name,
                    symbol,
                    max_age_days=max_age_days,
                    limit=fetch_limit,
                    fresh_only=True,
                )

        if len(db_articles) < min_articles_per_ticker:
            logger.warning(
                "Limited recent news ticker=%s available=%s required=%s",
                symbol,
                len(db_articles),
                min_articles_per_ticker,
            )
            warnings.append(
                f"Only {len(db_articles)} recent news articles available for {symbol}."
            )

        for article in db_articles:
            if article.url in seen_urls:
                continue
            seen_urls.add(article.url)
            articles.append(_article_to_dict(article, symbol))

    logger.info("Portfolio news ready articles=%s warnings=%s", len(articles), len(warnings))
    return articles, warnings
