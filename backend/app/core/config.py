from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SignalDesk API"
    app_env: str = "development"
    database_url: str = "postgresql+psycopg://signaldeck:signaldeck@localhost:5432/signaldeck"
    redis_url: str = "redis://localhost:6379/0"
    alpha_vantage_api_key: str | None = None
    openrouter_api_key: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
