"""Typed environment settings for the Scholarship Services backend."""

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

    service_name: str = "scholarship-services-backend"
    scholarships_env: Literal["development", "staging", "production", "test"] = "development"
    scholarships_public_url: str = "http://localhost:8001"
    scholarships_database_url: str = Field(
        default=(
            "postgresql+asyncpg://civicbridge_scholarships:change_me"
            "@127.0.0.1:5433/civicbridge_scholarships_db"
        ),
        repr=False,
    )
    scholarships_session_secret: str = Field(
        default=_DEFAULT_DEV_SESSION_SECRET,
        min_length=16,
        repr=False,
    )
    scholarships_cookie_secure: bool = False
    scholarships_allowed_origins: str = "http://localhost:3001"
    scholarships_mcp_allowed_origins: str = "http://127.0.0.1:3000,http://localhost:3001"
    scholarships_log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Deferred embedding & admin settings (embedding model and vector dimension are NOT finalized).
    scholarships_embedding_api_key: str = Field(default="", repr=False)
    scholarships_embedding_model: str = ""
    scholarships_admin_auth_config: str = Field(default="", repr=False)

    @field_validator("scholarships_database_url")
    @classmethod
    def validate_db_url(cls, value: str) -> str:
        if not value.startswith(("postgresql+asyncpg://", "postgresql://", "sqlite+")):
            raise ValueError("SCHOLARSHIPS_DATABASE_URL must be a valid SQLAlchemy PostgreSQL URL.")
        return value

    @field_validator("scholarships_public_url")
    @classmethod
    def validate_public_url(cls, value: str) -> str:
        if not value.startswith(("https://", "http://")):
            raise ValueError("SCHOLARSHIPS_PUBLIC_URL must start with https:// or http://.")
        return value.rstrip("/")

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if not self.is_production:
            return self

        secret = self.scholarships_session_secret
        stripped_secret = secret.strip()
        if (
            stripped_secret.lower() in _KNOWN_PLACEHOLDER_SECRETS
            or secret != stripped_secret
            or len(stripped_secret) < _MIN_PRODUCTION_SECRET_LENGTH
            or len(set(stripped_secret)) < _MIN_PRODUCTION_SECRET_UNIQUE_CHARS
        ):
            raise ValueError(
                "SCHOLARSHIPS_SESSION_SECRET must be a strong, non-default secret "
                f"(at least {_MIN_PRODUCTION_SECRET_LENGTH} characters with sufficient entropy) "
                "in production."
            )

        if not self.scholarships_cookie_secure:
            raise ValueError("SCHOLARSHIPS_COOKIE_SECURE must be True in production.")

        return self

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.scholarships_allowed_origins.split(",") if o.strip()]

    @property
    def mcp_allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.scholarships_mcp_allowed_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.scholarships_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
