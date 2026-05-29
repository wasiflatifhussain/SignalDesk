from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SignalDesk API"
    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql+psycopg://signaldeck:signaldeck@localhost:5432/signaldeck"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    cors_origin_regex: str = r"https?://(localhost|127\.0\.0\.1):\d+"
    market_data_provider: str = "alpha_vantage"
    alpha_vantage_api_key: str | None = None
    alpha_vantage_min_seconds_between_requests: float = 1.1
    alpha_vantage_quote_ttl_seconds: int = 15 * 60
    alpha_vantage_profile_ttl_seconds: int = 7 * 24 * 60 * 60
    alpha_vantage_history_ttl_seconds: int = 12 * 60 * 60
    alpha_vantage_news_ttl_seconds: int = 30 * 60
    report_news_max_tickers: int = 5
    news_fetch_limit_per_ticker: int = 50
    news_max_age_days: int = 10
    news_min_articles_per_ticker: int = 3
    report_news_max_per_ticker: int = 3
    report_news_ranked_limit: int = 50
    reports_list_limit: int = 50
    copilot_recent_message_limit: int = 6
    copilot_summary_trigger_message_count: int = 10
    copilot_max_message_length: int = 4000
    usage_limit_report_runs_per_user_per_day: int = 5
    usage_limit_copilot_messages_per_user_per_day: int = 30
    usage_limit_market_refreshes_per_user_per_day: int = 10
    usage_limit_global_ai_actions_per_day: int = 100
    usage_limit_global_expensive_actions_per_day: int = 200
    usage_market_refresh_cooldown_seconds: int = 120
    risk_lookback_days: int = 90
    risk_trading_days_per_year: int = 252
    risk_history_min_coverage: float = 0.8
    demo_user_external_id: str = "demo-local-user"
    demo_user_email: str = "demo@signaldeck.local"
    demo_user_display_name: str = "Demo User"
    default_portfolio_name: str = "Primary Portfolio"
    auth_allow_demo_fallback: bool = False
    auth_external_provider: str = "supabase"
    supabase_project_url: str | None = None
    supabase_jwt_issuer: str | None = None
    supabase_jwt_audience: str = "authenticated"
    ai_provider: str = "openrouter"
    openrouter_enabled: bool = True
    openrouter_api_key: str | None = None
    openrouter_report_model: str = "qwen/qwen3.6-plus"
    openrouter_repair_model: str = "qwen/qwen3.6-flash"
    openrouter_copilot_model: str = "qwen/qwen3.6-plus"
    openrouter_copilot_instant_model: str = "qwen/qwen3.6-flash"
    openrouter_copilot_thinking_model: str = "qwen/qwen3.6-plus"
    openrouter_copilot_max_tokens: int = 1800
    openrouter_copilot_summary_model: str = "qwen/qwen3.6-flash"
    openrouter_copilot_summary_max_tokens: int = 700
    openrouter_use_review_pass: bool = False
    openrouter_review_model: str = "deepseek/deepseek-r1"
    openrouter_review_max_tokens: int = 2500
    openrouter_temperature: float = 0.2
    openrouter_max_tokens: int = 4000
    openrouter_request_timeout_seconds: float = 60
    openrouter_site_url: str = "http://localhost:3000"
    openrouter_app_title: str = "SignalDesk"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
