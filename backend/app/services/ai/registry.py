from functools import lru_cache

from app.core.config import get_settings
from app.services.ai.openrouter_client import OpenRouterClient
from app.services.ai.types import AIProvider, AIProviderError


@lru_cache
def get_ai_provider() -> AIProvider:
    settings = get_settings()
    provider_name = settings.ai_provider.lower().strip()
    if provider_name == "openrouter":
        return OpenRouterClient()
    raise AIProviderError(
        f"AI provider '{settings.ai_provider}' is not supported.",
        code="provider_not_supported",
    )
