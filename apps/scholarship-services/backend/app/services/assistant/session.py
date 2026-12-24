"""Anonymous session scoping, CSRF, Origin checks, and bounded rate limiting (Phase C6).

IMPORTANT ARCHITECTURAL NOTE:
This module does NOT implement user authentication, accounts, or login/logout.
User authentication lives strictly on Citizen Portal (Origin A). The opaque
`cb_assistant_session` cookie scopes anonymous conversation workspace state on
Scholarship Services (Origin B) only.

Rate limiting (C6-04):
- Enforces bounded in-memory key storage (`max_keys` with expired-bucket sweep +
  oldest-key eviction) so cookie-rotation or bot floods cannot cause unbounded RAM growth.
- Throttles by client IP independently of session hash so omitting/rotating cookies
  cannot bypass rate limits.
- Never trusts arbitrary client-supplied `X-Forwarded-For` headers.
- Multi-replica / multi-worker deployments should place shared rate limiting (Redis or
  reverse-proxy `limit_req`) in front of the service; this per-process limiter provides
  safe single-worker defense-in-depth without adding unapproved infrastructure.
"""

import hashlib
import hmac
import re
import secrets
import threading
import time
from collections import OrderedDict, deque

from fastapi import Request, Response

from app.core.config import Settings
from app.core.exceptions import AppError

_VALID_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32,128}$")
_SAFE_CLIENT_HOST_RE = re.compile(r"^[A-Za-z0-9.:%-]{1,64}$")


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def is_valid_token_format(token: str | None) -> bool:
    """Validate strict URL-safe base64 charset and length bounds (C6-15)."""
    if not token or not isinstance(token, str):
        return False
    return bool(_VALID_TOKEN_RE.fullmatch(token))


def normalize_client_host(raw_host: str | None) -> str:
    """Normalize `request.client.host` safely without trusting forwarded headers."""
    if not raw_host or not isinstance(raw_host, str):
        return "unknown"
    stripped = raw_host.strip()
    if not _SAFE_CLIENT_HOST_RE.fullmatch(stripped):
        return "unknown"
    return stripped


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


def resolve_or_mint_session(request: Request, settings: Settings) -> tuple[str, str, bool]:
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
    """Thread-safe bounded in-memory sliding-window rate limiter (C6-04).

    Evicts expired buckets on every sweep and caps total tracked keys via LRU
    eviction (`max_keys`) to prevent memory exhaustion under key-rotation floods.
    For multi-worker/multi-replica deployments, enforce shared limits via Redis or
    reverse proxy in addition to this per-process guard.
    """

    def __init__(
        self,
        *,
        max_requests: int = 30,
        window_seconds: float = 60.0,
        max_keys: int = 4096,
    ) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._max_keys = max(1, max_keys)
        self._events: OrderedDict[str, deque[float]] = OrderedDict()
        # Separate IP bucket map prevents session-key churn from evicting IP throttles.
        self._ip_events: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()
        self._ops_since_sweep = 0

    @staticmethod
    def _evict_expired_map(store: OrderedDict[str, deque[float]], cutoff: float) -> None:
        stale_keys = [key for key, bucket in store.items() if not bucket or bucket[-1] <= cutoff]
        for key in stale_keys:
            store.pop(key, None)

    def _check_map(
        self, store: OrderedDict[str, deque[float]], key: str, *, now: float | None = None
    ) -> None:
        safe_key = key if isinstance(key, str) and 1 <= len(key) <= 128 else "unknown"
        ts = now if now is not None else time.monotonic()
        cutoff = ts - self._window_seconds
        with self._lock:
            self._ops_since_sweep += 1
            if self._ops_since_sweep >= 64 or len(store) >= self._max_keys:
                self._evict_expired_map(store, cutoff)
                self._ops_since_sweep = 0

            bucket = store.get(safe_key)
            if bucket is None:
                while len(store) >= self._max_keys:
                    store.popitem(last=False)
                bucket = deque()
                store[safe_key] = bucket
            else:
                store.move_to_end(safe_key)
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

    @property
    def tracked_key_count(self) -> int:
        with self._lock:
            return len(self._events)

    @property
    def tracked_ip_key_count(self) -> int:
        with self._lock:
            return len(self._ip_events)

    def check(self, key: str, *, now: float | None = None) -> None:
        self._check_map(self._events, key, now=now)

    def check_client_and_session(
        self,
        *,
        client_host: str | None,
        owner_hash: str | None = None,
        scope: str = "chat",
        now: float | None = None,
    ) -> None:
        """Throttle by client IP independently of session hash to stop cookie-rotation bypass."""
        host = normalize_client_host(client_host)
        self._check_map(self._ip_events, f"{scope}:ip:{host}", now=now)
        if owner_hash:
            safe_hash = owner_hash[:16] if len(owner_hash) >= 16 else "unknown"
            self._check_map(self._events, f"{scope}:sess:{safe_hash}", now=now)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()
            self._ip_events.clear()
            self._ops_since_sweep = 0
