"""In-memory per-process sliding-window rate limiter for auth endpoints.

Limitation: Intended for local development and single-replica deployments.
Multi-replica production deployments should enforce limits via a shared store
(e.g., Redis) or reverse proxy. Never trusts arbitrary X-Forwarded-For headers.
"""

from collections import deque
import threading
import time

from fastapi import Request, status

from app.core.exceptions import AppError


class InMemoryRateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = {}

    def check(self, key: str, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._events.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                retry_after = max(1, int(bucket[0] + window_seconds - now) + 1)
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


rate_limiter = InMemoryRateLimiter()


def enforce_rate_limit(
    request: Request,
    bucket: str,
    max_requests: int,
    window_seconds: int,
) -> None:
    """Apply rate limit using direct connection client host (ignores spoofable X-Forwarded-For)."""
    client_host = request.client.host if request.client and request.client.host else "unknown"
    allowed, retry_after = rate_limiter.check(
        key=f"{bucket}:{client_host}",
        max_requests=max_requests,
        window_seconds=window_seconds,
    )
    if not allowed:
        raise AppError(
            code="RATE_LIMITED",
            message=f"Too many requests. Please try again in {retry_after} seconds.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            retryable=True,
            headers={"Retry-After": str(retry_after)},
        )
