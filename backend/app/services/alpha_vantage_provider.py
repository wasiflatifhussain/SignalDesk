from datetime import date
from datetime import datetime
from datetime import timezone
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.cache import get_json, set_json
from app.services.providers.types import ProviderError
from app.services.rate_limiter import wait_for_rate_limit_slot

settings = get_settings()
logger = get_logger(__name__)

ALPHA_VANTAGE_URL = "https://www.alphavantage.co/query"


class MarketDataError(ProviderError):
    def __init__(self, message: str, code: str = "provider_error") -> None:
        super().__init__(message)
        self.code = code


def _require_api_key() -> str:
    if not settings.alpha_vantage_api_key:
        raise MarketDataError("Alpha Vantage API key is missing.", code="missing_api_key")
    return settings.alpha_vantage_api_key


def _decimal(value: Any) -> Decimal | None:
    if value in (None, "", "None"):
        return None
    try:
        return Decimal(str(value).replace(",", ""))
    except (InvalidOperation, ValueError):
        return None


def _respect_free_tier_burst_limit() -> None:
    wait_for_rate_limit_slot(
        "alpha-vantage",
        settings.alpha_vantage_min_seconds_between_requests,
    )


def _provider_error(message: Any) -> MarketDataError:
    text = str(message)
    normalized = text.lower()

    if "1 request per second" in normalized or "25 requests per day" in normalized:
        return MarketDataError("Alpha Vantage rate limit reached. Try again later.", code="rate_limited")
    if "premium" in normalized:
        return MarketDataError("Alpha Vantage endpoint requires a premium plan.", code="premium_required")
    if "invalid api call" in normalized or "error message" in normalized:
        return MarketDataError("Alpha Vantage rejected the request.", code="invalid_request")
    return MarketDataError("Alpha Vantage market data is temporarily unavailable.")


def _request(function: str, cache_key: str, ttl_seconds: int, **params: str) -> dict[str, Any]:
    cached = get_json(cache_key)
    if isinstance(cached, dict):
        logger.debug("Alpha Vantage cache hit function=%s cache_key=%s", function, cache_key)
        return cached

    query = {"function": function, "apikey": _require_api_key(), **params}
    safe_params = {key: value for key, value in params.items() if key != "apikey"}
    logger.info("Alpha Vantage request function=%s params=%s", function, safe_params)
    _respect_free_tier_burst_limit()
    try:
        with httpx.Client(timeout=20) as client:
            response = client.get(ALPHA_VANTAGE_URL, params=query)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        logger.warning("Alpha Vantage HTTP request failed function=%s error=%s", function, exc)
        raise MarketDataError("Alpha Vantage request failed.", code="provider_unavailable") from exc

    if "Error Message" in data:
        logger.warning("Alpha Vantage returned error function=%s", function)
        raise _provider_error(data["Error Message"])
    if "Note" in data:
        logger.warning("Alpha Vantage returned rate/provider note function=%s", function)
        raise _provider_error(data["Note"])
    if "Information" in data:
        logger.warning("Alpha Vantage returned provider information function=%s", function)
        raise _provider_error(data["Information"])

    set_json(cache_key, data, ttl_seconds)
    logger.info("Alpha Vantage response cached function=%s ttl_seconds=%s", function, ttl_seconds)
    return data


def get_quote(ticker: str) -> dict[str, Any]:
    symbol = ticker.upper()
    data = _request(
        "GLOBAL_QUOTE",
        cache_key=f"alpha:quote:{symbol}",
        ttl_seconds=settings.alpha_vantage_quote_ttl_seconds,
        symbol=symbol,
    )
    quote = data.get("Global Quote", {})
    price = _decimal(quote.get("05. price"))
    if price is None:
        raise MarketDataError(f"Quote unavailable for {symbol}.", code="quote_unavailable")

    return {
        "ticker": symbol,
        "current_price": price,
        "previous_close": _decimal(quote.get("08. previous close")),
        "raw_response": data,
    }


def get_company_profile(ticker: str) -> dict[str, Any]:
    symbol = ticker.upper()
    data = _request(
        "OVERVIEW",
        cache_key=f"alpha:profile:{symbol}",
        ttl_seconds=settings.alpha_vantage_profile_ttl_seconds,
        symbol=symbol,
    )
    if not data or not data.get("Symbol"):
        raise MarketDataError(f"Company profile unavailable for {symbol}.", code="profile_unavailable")

    return {
        "ticker": symbol,
        "company_name": data.get("Name"),
        "sector": data.get("Sector"),
        "industry": data.get("Industry"),
        "exchange": data.get("Exchange"),
        "currency": data.get("Currency"),
        "market_cap": _decimal(data.get("MarketCapitalization")),
        "raw_response": data,
    }


def get_historical_prices(ticker: str) -> list[dict[str, Any]]:
    symbol = ticker.upper()
    data = _request(
        "TIME_SERIES_DAILY",
        cache_key=f"alpha:history:{symbol}:daily:compact",
        ttl_seconds=settings.alpha_vantage_history_ttl_seconds,
        symbol=symbol,
        outputsize="compact",
    )
    series = data.get("Time Series (Daily)", {})
    if not series:
        raise MarketDataError(f"Historical prices unavailable for {symbol}.", code="history_unavailable")

    rows = []
    for day, values in series.items():
        rows.append(
            {
                "ticker": symbol,
                "date": date.fromisoformat(day),
                "open": _decimal(values.get("1. open")),
                "high": _decimal(values.get("2. high")),
                "low": _decimal(values.get("3. low")),
                "close": _decimal(values.get("4. close")),
                "adjusted_close": _decimal(values.get("4. close")),
                "volume": int(values["5. volume"]) if values.get("5. volume") else None,
            }
        )
    return rows


def _published_at(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def get_news_sentiment(tickers: list[str], limit: int = 50) -> list[dict[str, Any]]:
    symbols = sorted({ticker.upper() for ticker in tickers if ticker})
    if not symbols:
        return []

    joined = ",".join(symbols)
    data = _request(
        "NEWS_SENTIMENT",
        cache_key=f"alpha:news:{joined}:{limit}",
        ttl_seconds=settings.alpha_vantage_news_ttl_seconds,
        tickers=joined,
        sort="RELEVANCE",
        limit=str(limit),
    )
    feed = data.get("feed", [])
    if not isinstance(feed, list):
        raise MarketDataError("News sentiment feed unavailable.", code="news_unavailable")

    rows = []
    for item in feed:
        if not isinstance(item, dict):
            continue
        ticker_sentiment = [
            row
            for row in item.get("ticker_sentiment", [])
            if isinstance(row, dict) and row.get("ticker") in symbols
        ]
        rows.append(
            {
                "title": item.get("title"),
                "url": item.get("url"),
                "summary": item.get("summary"),
                "source": item.get("source"),
                "published_at": _published_at(item.get("time_published")),
                "overall_sentiment_score": _decimal(item.get("overall_sentiment_score")),
                "overall_sentiment_label": item.get("overall_sentiment_label"),
                "ticker_sentiment": ticker_sentiment,
                "raw_response": item,
            }
        )
    return rows
