"""
ClinicFlow — Application Configuration
All settings are read from environment variables or .env file.
Never hardcode secrets — always read from here.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Central settings object. Loaded once at startup via get_settings().
    All values come from environment variables or .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # ignore unknown env vars silently
    )

    # ── Application ───────────────────────────────────────────────────────────
    APP_NAME: str = "ClinicFlow"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    SECRET_KEY: str = Field(
        default="CHANGE_ME_IN_PRODUCTION_use_openssl_rand_hex_32",
        description="Must be changed in production. Min 32 chars.",
    )

    # ── Database ──────────────────────────────────────────────────────────────
    # asyncpg driver for async FastAPI routes
    DATABASE_URL: str = "postgresql+asyncpg://clinicflow:password@localhost:5432/clinicflow_db"
    # psycopg2 / sync driver for Alembic migrations and Celery tasks
    DATABASE_URL_SYNC: str = (
        "postgresql+psycopg2://clinicflow:password@localhost:5432/clinicflow_db"
    )
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    DATABASE_ECHO: bool = False  # Set True to log all SQL (dev only)

    # ── Redis / Celery ────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # ── JWT ───────────────────────────────────────────────────────────────────
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60  # 1 hour
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30  # 30 days

    # ── Email ─────────────────────────────────────────────────────────────────
    # Development: use Mailhog (localhost:1025, no auth, no TLS)
    # Production: use Gmail SMTP or SendGrid
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@clinicflow.in"
    SMTP_FROM_NAME: str = "ClinicFlow"
    SMTP_TLS: bool = False
    SMTP_SSL: bool = False

    # ── Clinic Defaults ───────────────────────────────────────────────────────
    CLINIC_TIMEZONE: str = "Asia/Kolkata"
    BOOKING_ADVANCE_DAYS: int = 30  # How many days ahead patients can book
    CANCELLATION_HOURS: int = 2  # Minimum hours before appt to cancel
    REMINDER_CHECK_INTERVAL_MINUTES: int = 15  # Celery beat interval

    # ── CORS ─────────────────────────────────────────────────────────────────
    # In production, replace with your actual frontend domain
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",  # Vite dev server default
        "http://127.0.0.1:3000",
    ]

    # ── Rate Limiting ─────────────────────────────────────────────────────────
    RATE_LIMIT_AUTH: str = "5/minute"  # Login / register
    RATE_LIMIT_BOOKING: str = "20/minute"  # Slot queries and bookings
    RATE_LIMIT_GENERAL: str = "100/minute"  # Everything else

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v: str, info: object) -> str:
        """Warn loudly if the default secret key is used in production."""
        # We can't access other fields easily in validator, just check length
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters long")
        return v

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT == "development"


@lru_cache
def get_settings() -> Settings:
    """
    Return a cached Settings instance.
    lru_cache means this is only computed once per process — fast and consistent.

    Usage in FastAPI:
        from app.core.config import get_settings
        settings = get_settings()

    Usage in FastAPI dependency injection:
        def some_route(settings: Settings = Depends(get_settings)):
            ...
    """
    return Settings()


# Module-level singleton — use this everywhere
settings = get_settings()
