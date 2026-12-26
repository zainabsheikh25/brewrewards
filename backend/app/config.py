from __future__ import annotations

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "BrewRewards API"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str = "sqlite:///./brewrewards.db"

    JWT_SECRET_KEY: str = "dev-brewrewards-secret-key-please-rotate-in-production-2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 10

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    PUBLIC_WEB_URL: str = "http://localhost:3000"

    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_ENABLED: bool = False

    GOOGLE_WALLET_ISSUER_ID: str = ""
    GOOGLE_WALLET_SERVICE_ACCOUNT_JSON: str = ""
    GOOGLE_WALLET_SIMULATE_FAILURE: bool = False

    JOIN_RATE_LIMIT_PER_MINUTE: int = 20
    REDEMPTION_RATE_LIMIT_PER_MINUTE: int = 15

    SEED_DEMO_DATA: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
