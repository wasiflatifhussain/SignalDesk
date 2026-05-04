from datetime import date, datetime
from decimal import Decimal
from typing import Any, Protocol, TypedDict


class ProviderError(RuntimeError):
    def __init__(self, message: str, code: str = "provider_error") -> None:
        super().__init__(message)
        self.code = code


class NormalizedQuote(TypedDict):
    ticker: str
    current_price: Decimal
    previous_close: Decimal | None
    raw_response: dict[str, Any]


class NormalizedCompanyProfile(TypedDict):
    ticker: str
    company_name: str | None
    sector: str | None
    industry: str | None
    exchange: str | None
    currency: str | None
    market_cap: Decimal | None
    raw_response: dict[str, Any]


class NormalizedHistoricalPrice(TypedDict):
    ticker: str
    date: date
    open: Decimal | None
    high: Decimal | None
    low: Decimal | None
    close: Decimal | None
    adjusted_close: Decimal | None
    volume: int | None


class NormalizedNewsArticle(TypedDict, total=False):
    title: str | None
    url: str | None
    summary: str | None
    source: str | None
    published_at: datetime | None
    overall_sentiment_score: Decimal | None
    overall_sentiment_label: str | None
    ticker_sentiment: list[dict[str, Any]]
    raw_response: dict[str, Any]


class MarketDataProvider(Protocol):
    name: str

    def get_quote(self, ticker: str) -> NormalizedQuote: ...

    def get_company_profile(self, ticker: str) -> NormalizedCompanyProfile: ...

    def get_historical_prices(self, ticker: str) -> list[NormalizedHistoricalPrice]: ...

    def get_news_sentiment(self, tickers: list[str], limit: int = 50) -> list[NormalizedNewsArticle]: ...
