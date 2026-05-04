from app.services import alpha_vantage_provider
from app.services.providers.types import (
    NormalizedCompanyProfile,
    NormalizedHistoricalPrice,
    NormalizedNewsArticle,
    NormalizedQuote,
)


class AlphaVantageProvider:
    name = "alpha_vantage"

    def get_quote(self, ticker: str) -> NormalizedQuote:
        return alpha_vantage_provider.get_quote(ticker)

    def get_company_profile(self, ticker: str) -> NormalizedCompanyProfile:
        return alpha_vantage_provider.get_company_profile(ticker)

    def get_historical_prices(self, ticker: str) -> list[NormalizedHistoricalPrice]:
        return alpha_vantage_provider.get_historical_prices(ticker)

    def get_news_sentiment(self, tickers: list[str], limit: int = 50) -> list[NormalizedNewsArticle]:
        return alpha_vantage_provider.get_news_sentiment(tickers, limit=limit)
