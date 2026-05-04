from functools import lru_cache

from app.core.config import get_settings
from app.services.providers.alpha_vantage import AlphaVantageProvider
from app.services.providers.types import MarketDataProvider, ProviderError


@lru_cache
def get_market_data_provider() -> MarketDataProvider:
    settings = get_settings()
    provider_name = settings.market_data_provider.lower()
    if provider_name == AlphaVantageProvider.name:
        return AlphaVantageProvider()
    raise ProviderError(
        f"Unsupported market data provider: {settings.market_data_provider}",
        code="provider_not_supported",
    )
