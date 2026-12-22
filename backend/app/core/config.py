from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Cortex Nova Hospital Portal"
    environment: Literal["development", "staging", "production", "test"] = "development"
    log_level: str = "INFO"

    database_url: str = Field(
        default="sqlite:///./cortex_nova_dev.db",
        description="Neon PostgreSQL URL (postgresql+psycopg://...) or SQLite for local tests.",
    )

    jwt_secret_key: str = Field(
        default="dev-only-insecure-secret-change-in-production-32bytes",
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    login_rate_limit: str = "10/minute"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_postgres_url(cls, value: str) -> str:
        from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

        raw = str(value).strip()
        if raw.lower().startswith("psql "):
            raw = raw[5:].strip()
        if (raw.startswith("'") and raw.endswith("'")) or (raw.startswith('"') and raw.endswith('"')):
            raw = raw[1:-1].strip()

        if raw.startswith("postgres://"):
            raw = "postgresql+pg8000://" + raw[len("postgres://") :]
        elif raw.startswith("postgresql://"):
            raw = "postgresql+pg8000://" + raw[len("postgresql://") :]
        elif raw.startswith("postgresql+psycopg://"):
            raw = "postgresql+pg8000://" + raw[len("postgresql+psycopg://") :]

        if raw.startswith("postgresql+pg8000://"):
            parsed = urlparse(raw)
            filtered_qs = [
                (k, v)
                for k, v in parse_qsl(parsed.query, keep_blank_values=True)
                if k.lower() not in ("sslmode", "channel_binding")
            ]
            raw = urlunparse(parsed._replace(query=urlencode(filtered_qs)))
        return raw

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        if self.environment == "production" and "*" in origins:
            raise ValueError("Wildcard CORS origin '*' is forbidden in production.")
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
