from datetime import date
from decimal import Decimal, InvalidOperation
from threading import Lock
from time import monotonic, sleep
from typing import Any

import httpx

from app.core.config import get_settings
from app.services.cache import get_json, set_json, wait_for_rate_limit_slot

settings = get_settings()

ALPHA_VANTAGE_URL = "https://www.alphavantage.co/query"
QUOTE_TTL_SECONDS = 15 * 60
PROFILE_TTL_SECONDS = 7 * 24 * 60 * 60
HISTORY_TTL_SECONDS = 12 * 60 * 60
MIN_SECONDS_BETWEEN_REQUESTS = 1.1
_request_lock = Lock()
_last_request_at = 0.0


class MarketDataError(RuntimeError):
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
    global _last_request_at

    if wait_for_rate_limit_slot("alpha-vantage", MIN_SECONDS_BETWEEN_REQUESTS):
        return

    with _request_lock:
        elapsed = monotonic() - _last_request_at
        if elapsed < MIN_SECONDS_BETWEEN_REQUESTS:
            sleep(MIN_SECONDS_BETWEEN_REQUESTS - elapsed)
        _last_request_at = monotonic()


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
        return cached

    query = {"function": function, "apikey": _require_api_key(), **params}
    _respect_free_tier_burst_limit()
    with httpx.Client(timeout=20) as client:
        response = client.get(ALPHA_VANTAGE_URL, params=query)
        response.raise_for_status()
        data = response.json()

    if "Error Message" in data:
        raise _provider_error(data["Error Message"])
    if "Note" in data:
        raise _provider_error(data["Note"])
    if "Information" in data:
        raise _provider_error(data["Information"])

    set_json(cache_key, data, ttl_seconds)
    return data


def get_quote(ticker: str) -> dict[str, Any]:
    symbol = ticker.upper()
    data = _request(
        "GLOBAL_QUOTE",
        cache_key=f"alpha:quote:{symbol}",
        ttl_seconds=QUOTE_TTL_SECONDS,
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
        ttl_seconds=PROFILE_TTL_SECONDS,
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
        ttl_seconds=HISTORY_TTL_SECONDS,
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
