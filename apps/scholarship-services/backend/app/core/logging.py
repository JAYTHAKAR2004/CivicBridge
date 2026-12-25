"""Structured JSON logging with strict secret & PII redaction."""

import contextvars
import json
import logging
import os
import re
import sys
from datetime import UTC, datetime
from typing import Any

_TRACEBACK_ENABLED_ENVS: frozenset[str] = frozenset({"development", "test"})


def _resolve_environment(env: str | None) -> str:
    if env is not None:
        return env.strip().lower()
    raw = os.getenv("SCHOLARSHIPS_ENV", "development").strip().lower()
    return raw or "development"


request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")

REDACTED = "[REDACTED]"

SENSITIVE_KEYS: frozenset[str] = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "x-csrf-token",
        "password",
        "password_hash",
        "passwd",
        "otp",
        "cvv",
        "token",
        "token_hash",
        "session_token",
        "session_secret",
        "scholarships_session_secret",
        "owner_session_hash",
        "csrf_token",
        "csrf_token_hash",
        "api_key",
        "embedding_api_key",
        "gemini_api_key",
        "scholarships_gemini_api_key",
        "secret",
        "email",
        "phone",
        "mobile",
        "upi",
        "ifsc",
        "annual_family_income",
        "aadhaar",
        "aadhaar_number",
        "pan",
        "pan_number",
        "bank_account",
        "bank_account_number",
    }
)

_SENSITIVE_KEY_SUBSTRINGS: tuple[str, ...] = (
    "password",
    "secret",
    "api_key",
    "token",
    "cookie",
    "authorization",
    "aadhaar",
    "bank_account",
    "gemini_key",
)

_SECRET_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(
        r"\b(sk-[A-Za-z0-9_-]{12,}|AIza[A-Za-z0-9_-]{12,}|otk_[A-Za-z0-9_-]{12,}"
        r"|ghp_[A-Za-z0-9]{20,})\b"
    ),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"\b[A-Za-z0-9._-]{2,64}@[A-Za-z][A-Za-z0-9]{1,32}(?!\.[A-Za-z])\b"),
    re.compile(r"\b[A-Za-z]{5}\d{4}[A-Za-z]\b"),
    re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)"),
    re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"),
)


def redact_value(value: Any, key: str | None = None) -> Any:
    if key is not None:
        lowered_key = key.lower()
        if lowered_key in SENSITIVE_KEYS or any(
            sub in lowered_key for sub in _SENSITIVE_KEY_SUBSTRINGS
        ):
            return REDACTED
    if isinstance(value, dict):
        return {k: redact_value(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(v) for v in value]
    if isinstance(value, str):
        cleaned = value
        for pattern in _SECRET_VALUE_PATTERNS:
            cleaned = pattern.sub(REDACTED, cleaned)
        return cleaned
    return value


class JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line redacted JSON.

    In production (and any non-development/non-test environment), raw exception
    messages and traceback contents are suppressed and only `exception_type` is
    emitted alongside the correlated `request_id`.
    """

    def __init__(self, service_name: str, env: str | None = None) -> None:
        super().__init__()
        self.service_name = service_name
        self.env = _resolve_environment(env)

    @property
    def _expose_tracebacks(self) -> bool:
        return self.env in _TRACEBACK_ENABLED_ENVS

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "service": self.service_name,
            "logger": record.name,
            "request_id": request_id_ctx.get(),
            "message": redact_value(record.getMessage()),
        }
        extra_data = getattr(record, "extra_data", None)
        if isinstance(extra_data, dict):
            payload["data"] = redact_value(extra_data)
        if record.exc_info:
            if self._expose_tracebacks:
                payload["exception"] = redact_value(self.formatException(record.exc_info))
            elif isinstance(record.exc_info, tuple) and record.exc_info[0] is not None:
                payload["exception_type"] = record.exc_info[0].__name__
            else:
                payload["exception_type"] = "Exception"
        return json.dumps(payload, default=str)


def configure_logging(service_name: str, level: str = "INFO", env: str | None = None) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter(service_name=service_name, env=env))
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
