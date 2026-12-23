"""Typed environment settings for the Citizen Portal backend."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_DEV_SESSION_SECRET = "dev-only-change-before-production"
_KNOWN_PLACEHOLDER_SECRETS: frozenset[str] = frozenset(
    {
        _DEFAULT_DEV_SESSION_SECRET,
        "replace_with_long_random_session_secret",
        "change_me",
        "changeme",
    }
)
_MIN_PRODUCTION_SECRET_LENGTH = 32
_MIN_PRODUCTION_SECRET_UNIQUE_CHARS = 12


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        hide_input_in_errors=True,
    )

    service_name: str = "citizen-portal-backend"
    portal_env: Literal["development", "staging", "production", "test"] = "development"
    portal_database_url: str = Field(
        default="postgresql+asyncpg://civicbridge_portal:change_me@127.0.0.1:5432/civicbridge_portal_db",
        repr=False,
    )
    portal_session_secret: str = Field(
        default=_DEFAULT_DEV_SESSION_SECRET,
        min_length=16,
        repr=False,
    )
    portal_allowed_origins: str = "http://127.0.0.1:3000"
    portal_cookie_secure: bool = False
    portal_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    portal_session_cookie_name: str = "cb_portal_session"
    portal_session_ttl_seconds: int = Field(default=86400, ge=300, le=2_592_000)
    portal_auth_rate_limit_max: int = Field(default=10, ge=1, le=1000)
    portal_auth_rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    portal_log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Optional Mode B publisher_funded proxy settings (disabled in Phase A).
    portal_publisher_funded_enabled: bool = False
    portal_default_llm_api_key: str = Field(default="", repr=False)
    portal_llm_model_allowlist: str = ""
    portal_llm_max_tokens: int = Field(default=1024, ge=1, le=8192)
    portal_llm_rate_limit: str = "20/minute"

    @field_validator("portal_database_url")
    @classmethod
    def validate_db_url(cls, value: str) -> str:
        if not value.startswith(("postgresql+asyncpg://", "postgresql://", "sqlite+")):
            raise ValueError("PORTAL_DATABASE_URL must be a valid SQLAlchemy PostgreSQL URL.")
        return value

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if not self.is_production:
            return self

        secret = self.portal_session_secret
        stripped_secret = secret.strip()
        if (
            stripped_secret.lower() in _KNOWN_PLACEHOLDER_SECRETS
            or secret != stripped_secret
            or len(stripped_secret) < _MIN_PRODUCTION_SECRET_LENGTH
            or len(set(stripped_secret)) < _MIN_PRODUCTION_SECRET_UNIQUE_CHARS
        ):
            raise ValueError(
                "PORTAL_SESSION_SECRET must be a strong, non-default secret "
                f"(at least {_MIN_PRODUCTION_SECRET_LENGTH} characters with sufficient entropy) "
                "in production."
            )

        if not self.portal_cookie_secure:
            raise ValueError("PORTAL_COOKIE_SECURE must be True in production.")

        return self

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.portal_allowed_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.portal_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
