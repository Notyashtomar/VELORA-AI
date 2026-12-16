"""Application settings. Secrets come from the environment, never from source code."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    database_url: str = "sqlite:///./valora.db"
    jwt_secret: str = "dev-only-change-me"
    jwt_exp_minutes: int = 60 * 24 * 14
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    data_provider: str = "auto"
    fmp_api_key: str = ""
    fmp_base_url: str = "https://financialmodelingprep.com/stable"
    alphavantage_api_key: str = ""
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    sec_user_agent: str = "VALORA AI research@localhost"
    statement_cache_ttl_seconds: int = 60 * 60 * 12
    quote_cache_ttl_seconds: int = 60 * 15

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
