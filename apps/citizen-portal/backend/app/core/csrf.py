"""CSRF synchronizer token, Origin, and Sec-Fetch-Site validation helpers."""

import logging

from fastapi import Request, status

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import verify_token_hash

logger = logging.getLogger(__name__)

CSRF_HEADER_NAME = "X-CSRF-Token"


def validate_origin_and_fetch_site(request: Request, settings: Settings) -> None:
    """Reject cross-origin state-changing browser requests violating the origin policy."""
    origin = request.headers.get("Origin")
    if origin is not None and origin not in settings.allowed_origins_list:
        logger.warning(
            "auth.origin.rejected",
            extra={"extra_data": {"method": request.method, "path": request.url.path}},
        )
        raise AppError(
            code="ORIGIN_NOT_ALLOWED",
            message="Cross-origin request rejected.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    sec_fetch_site = request.headers.get("Sec-Fetch-Site")
    if sec_fetch_site is not None and sec_fetch_site.lower() == "cross-site":
        logger.warning(
            "auth.fetch_site.rejected",
            extra={"extra_data": {"method": request.method, "path": request.url.path}},
        )
        raise AppError(
            code="CSRF_INVALID",
            message="Cross-site request rejected.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


def validate_csrf_token(
    request: Request,
    expected_csrf_token_hash: str,
    settings: Settings,
) -> None:
    """Enforce Origin/Sec-Fetch-Site plus session-bound X-CSRF-Token verification."""
    validate_origin_and_fetch_site(request, settings)

    raw_csrf = request.headers.get(CSRF_HEADER_NAME)
    if not raw_csrf or not verify_token_hash(
        raw_token=raw_csrf,
        expected_hash=expected_csrf_token_hash,
        secret=settings.portal_session_secret,
    ):
        logger.warning(
            "auth.csrf.rejected",
            extra={"extra_data": {"method": request.method, "path": request.url.path}},
        )
        raise AppError(
            code="CSRF_INVALID",
            message="Missing or invalid CSRF token.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
