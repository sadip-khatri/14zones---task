"""Application configuration, loaded from environment variables (and .env files)."""

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_SECRET = "change-me-in-production-use-openssl-rand-hex-32"


class Settings(BaseSettings):
    # `.env` in the backend dir wins over the repo-root `.env`.
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ---
    APP_NAME: str = "Service Booking API"
    ENVIRONMENT: str = "development"  # development | test | production
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"
    # Comma separated list of allowed browser origins.
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # --- Database ---
    DATABASE_URL: str = "postgresql+psycopg://booking:booking@localhost:5432/booking"
    DB_ECHO: bool = False

    # --- Auth / JWT ---
    SECRET_KEY: str = INSECURE_DEFAULT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # --- Booking business rules ---
    BOOKING_MIN_LEAD_MINUTES: int = 30  # earliest a booking may start, from "now"
    BOOKING_MAX_ADVANCE_DAYS: int = 180  # furthest ahead a booking may be made
    BOOKING_SLOT_MINUTES: int = 15  # bookings must start on this boundary
    CANCELLATION_CUTOFF_HOURS: int = 2  # customers cannot cancel inside this window

    # --- Seed data (used by `python -m app.scripts.seed`) ---
    ADMIN_EMAIL: str = "admin@example.com"
    ADMIN_PASSWORD: str = "Admin@12345"
    ADMIN_NAME: str = "System Admin"
    SEED_DEMO_DATA: bool = False

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @model_validator(mode="after")
    def _reject_insecure_secret_in_production(self) -> "Settings":
        if self.ENVIRONMENT == "production" and (
            self.SECRET_KEY == INSECURE_DEFAULT_SECRET or len(self.SECRET_KEY) < 32
        ):
            raise ValueError("SECRET_KEY must be set to a random value of 32+ characters in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
