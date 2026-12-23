"""Anonymous session scoping, CSRF, Origin checks, and rate limiting for Phase C6.

IMPORTANT ARCHITECTURAL NOTE:
This module does NOT implement user authentication, accounts, or login/logout.
User authentication lives strictly on Citizen Portal (Origin A). The opaque
`cb_assistant_session` cookie scopes anonymous conversation workspace state on
Scholarship Services (Origin B) only.

Lifecycle:
- Creation: On POST /api/v1/assistant/chat when no valid cookie is present, mint
  a CSPRNG token (`secrets.token_urlsafe(32)`), store ONLY its keyed HMAC-SHA256
  digest (`owner_session_hash`) on `assistant_conversations`, and return the
  cookie with `HttpOnly; SameSite=Lax; Path=/` (+ `Secure` in production).
- Expiration: Conversations expire after TTL (default 7 days), refreshed on
  active turns; cookie Max-Age matches TTL.
- Rotation: Invalid/malformed cookies trigger minting a fresh opaque token.
- Revocation: `DELETE /api/v1/assistant/conversations/{conversation_id}` requires
  matching `owner_session_hash`, Origin/Sec-Fetch-Site validation, and a valid
  HMAC-derived `X-CSRF-Token` header; cascades messages immediately.
"""

import hashlib
import hmac
import secrets
import threading
import time
from collections import deque

from fastapi import Request, Response

from app.core.config import Settings
from app.core.exceptions import AppError

_MIN_TOKEN_LEN = 32
_MAX_TOKEN_LEN = 128


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def is_valid_token_format(token: str | None) -> bool:
    if not token or not isinstance(token, str):
        return False
    return _MIN_TOKEN_LEN <= len(token) <= _MAX_TOKEN_LEN


def hash_owner_session(raw_token: str, secret: str) -> str:
    """Compute keyed HMAC-SHA256 owner hash; raw tokens are never stored in DB."""
    return hmac.new(
        secret.encode("utf-8"),
        f"assistant_owner:{raw_token}".encode(),
        hashlib.sha256,
    ).hexdigest()


def derive_csrf_token(raw_token: str, secret: str) -> str:
    """Derive a session-bound CSRF token without requiring a separate session table."""
    return hmac.new(
        secret.encode("utf-8"),
        f"assistant_csrf:{raw_token}".encode(),
        hashlib.sha256,
    ).hexdigest()


def resolve_or_mint_session(
    request: Request, settings: Settings
) -> tuple[str, str, bool]:
    """Return `(raw_token, owner_session_hash, is_new_cookie)` for chat requests."""
    existing = request.cookies.get(settings.scholarships_assistant_session_cookie_name)
    if is_valid_token_format(existing):
        assert existing is not None
        return existing, hash_owner_session(existing, settings.scholarships_session_secret), False
    fresh = generate_session_token()
    return fresh, hash_owner_session(fresh, settings.scholarships_session_secret), True


def require_existing_session(request: Request, settings: Settings) -> tuple[str, str]:
    """Return `(raw_token, owner_session_hash)` or raise 401 when missing/invalid."""
    existing = request.cookies.get(settings.scholarships_assistant_session_cookie_name)
    if not is_valid_token_format(existing):
        raise AppError(
            code="ASSISTANT_SESSION_REQUIRED",
            message="An active assistant session cookie is required to access conversations.",
            status_code=401,
            retryable=False,
        )
    assert existing is not None
    return existing, hash_owner_session(existing, settings.scholarships_session_secret)


def attach_session_cookies_and_csrf(
    response: Response,
    *,
    raw_token: str,
    settings: Settings,
    set_session_cookie: bool,
) -> str:
    csrf_token = derive_csrf_token(raw_token, settings.scholarships_session_secret)
    if set_session_cookie:
        response.set_cookie(
            key=settings.scholarships_assistant_session_cookie_name,
            value=raw_token,
            max_age=settings.scholarships_assistant_conversation_ttl_days * 86400,
            httponly=True,
            secure=settings.scholarships_cookie_secure,
            samesite="lax",
            path="/",
        )
    response.headers["X-CSRF-Token"] = csrf_token
    response.headers["Cache-Control"] = "no-store"
    return csrf_token


def validate_origin_and_csrf(
    request: Request,
    *,
    raw_token: str,
    settings: Settings,
) -> None:
    """Enforce Origin / Sec-Fetch-Site and HMAC-derived X-CSRF-Token on destructive calls."""
    origin = request.headers.get("origin")
    if origin:
        normalized_origin = origin.rstrip("/")
        allowed = {o.rstrip("/") for o in settings.allowed_origins_list}
        allowed.add(settings.scholarships_public_url.rstrip("/"))
        if normalized_origin not in allowed:
            raise AppError(
                code="ORIGIN_REJECTED",
                message="Cross-origin request rejected.",
                status_code=403,
                retryable=False,
            )

    sec_fetch_site = request.headers.get("sec-fetch-site", "").strip().lower()
    if sec_fetch_site == "cross-site":
        raise AppError(
            code="CSRF_REJECTED",
            message="Cross-site destructive request rejected.",
            status_code=403,
            retryable=False,
        )

    supplied_csrf = request.headers.get("x-csrf-token", "").strip()
    expected_csrf = derive_csrf_token(raw_token, settings.scholarships_session_secret)
    if not supplied_csrf or not hmac.compare_digest(supplied_csrf, expected_csrf):
        raise AppError(
            code="CSRF_TOKEN_INVALID",
            message="Missing or invalid X-CSRF-Token header.",
            status_code=403,
            retryable=False,
        )


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-process limiter (use Redis/proxy for multi-replica prod)."""

    def __init__(self, *, max_requests: int = 30, window_seconds: float = 60.0) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, *, now: float | None = None) -> None:
        ts = now if now is not None else time.monotonic()
        cutoff = ts - self._window_seconds
        with self._lock:
            bucket = self._events.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self._max_requests:
                raise AppError(
                    code="RATE_LIMIT_EXCEEDED",
                    message="Too many assistant requests. Please wait a moment and try again.",
                    status_code=429,
                    retryable=True,
                )
            bucket.append(ts)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()
