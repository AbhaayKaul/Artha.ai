"""
Application Configuration
Uses pydantic-settings for environment variable management
"""

from functools import lru_cache
from typing import List, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ==========================================================================
    # APPLICATION
    # ==========================================================================
    app_name: str = "Artha.ai"
    app_version: str = "0.1.0"
    environment: str = Field(default="development", alias="ENVIRONMENT")
    debug: bool = Field(default=True, alias="DEBUG")
    secret_key: str = Field(default="dev-secret-key-change-in-production", alias="SECRET_KEY")
    api_version: str = Field(default="v1", alias="API_VERSION")

    # ==========================================================================
    # SERVER
    # ==========================================================================
    host: str = Field(default="0.0.0.0", alias="HOST")
    port: int = Field(default=8000, alias="PORT")
    workers: int = Field(default=1, alias="WORKERS")

    # ==========================================================================
    # DATABASE
    # ==========================================================================
    # SQLite for local development, PostgreSQL for production
    database_url: str = Field(
        default="sqlite:///./artha.db",
        alias="DATABASE_URL",
    )
    database_pool_size: int = Field(default=10, alias="DATABASE_POOL_SIZE")
    database_max_overflow: int = Field(default=20, alias="DATABASE_MAX_OVERFLOW")

    # ==========================================================================
    # REDIS (Optional - can be disabled for local dev)
    # ==========================================================================
    redis_url: Optional[str] = Field(default=None, alias="REDIS_URL")
    redis_cache_ttl: int = Field(default=300, alias="REDIS_CACHE_TTL")
    redis_enabled: bool = Field(default=False, alias="REDIS_ENABLED")

    # ==========================================================================
    # EXTERNAL APIs
    # ==========================================================================
    news_api_key: Optional[str] = Field(default=None, alias="NEWS_API_KEY")
    gnews_api_key: Optional[str] = Field(default=None, alias="GNEWS_API_KEY")

    # ==========================================================================
    # ALERTS
    # ==========================================================================
    sendgrid_api_key: Optional[str] = Field(default=None, alias="SENDGRID_API_KEY")
    telegram_bot_token: Optional[str] = Field(default=None, alias="TELEGRAM_BOT_TOKEN")
    twilio_account_sid: Optional[str] = Field(default=None, alias="TWILIO_ACCOUNT_SID")
    twilio_auth_token: Optional[str] = Field(default=None, alias="TWILIO_AUTH_TOKEN")

    # ==========================================================================
    # ML MODEL
    # ==========================================================================
    model_path: str = Field(default="/app/models/artifacts", alias="MODEL_PATH")
    active_model_version: str = Field(default="v1.0.0", alias="ACTIVE_MODEL_VERSION")

    # ==========================================================================
    # CELERY
    # ==========================================================================
    celery_broker_url: str = Field(
        default="redis://localhost:6379/0", alias="CELERY_BROKER_URL"
    )
    celery_result_backend: str = Field(
        default="redis://localhost:6379/1", alias="CELERY_RESULT_BACKEND"
    )

    # ==========================================================================
    # CORS
    # ==========================================================================
    allowed_origins_str: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        alias="ALLOWED_ORIGINS",
    )

    @property
    def allowed_origins(self) -> List[str]:
        """Parse CORS origins from comma-separated string."""
        if not self.allowed_origins_str:
            return ["http://localhost:3000", "http://127.0.0.1:3000"]
        return [origin.strip() for origin in self.allowed_origins_str.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def is_development(self) -> bool:
        return self.environment.lower() == "development"


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance.
    Uses lru_cache to ensure settings are only loaded once.
    """
    return Settings()


# Convenience export
settings = get_settings()
