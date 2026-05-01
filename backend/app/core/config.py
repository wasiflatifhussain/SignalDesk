from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SignalDesk API"
    app_env: str = "development"
    database_url: str = "postgresql+psycopg://signaldeck:signaldeck@localhost:5432/signaldeck"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    cors_origin_regex: str = r"https?://(localhost|127\.0\.0\.1):\d+"
    alpha_vantage_api_key: str | None = None
    alpha_vantage_min_seconds_between_requests: float = 1.1
    risk_lookback_days: int = 90
    risk_trading_days_per_year: int = 252
    risk_history_min_coverage: float = 0.8
    demo_user_external_id: str = "demo-local-user"
    demo_user_email: str = "demo@signaldeck.local"
    demo_user_display_name: str = "Demo User"
    default_portfolio_name: str = "Demo Portfolio"
    auth_allow_demo_fallback: bool = False
    auth_external_provider: str = "supabase"
    supabase_project_url: str | None = None
    supabase_jwt_issuer: str | None = None
    supabase_jwt_audience: str = "authenticated"
    openrouter_api_key: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
