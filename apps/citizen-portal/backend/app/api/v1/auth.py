"""Authentication & DB-backed opaque session endpoints for Citizen Portal."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_session, require_csrf_session
from app.core.config import Settings, get_settings
from app.core.csrf import validate_origin_and_fetch_site
from app.core.rate_limit import enforce_rate_limit
from app.db.session import get_db_session
from app.schemas.auth import CsrfTokenResponse, LoginRequest, LoginResponse, RegisterRequest, UserPublic
from app.services.auth_service import (
    AuthenticatedSession,
    authenticate_and_create_session,
    register_user,
    revoke_session,
    rotate_csrf_token,
)
from shared.common.enums import Language

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


@router.post("/register", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
async def register(
    request: Request,
    response: Response,
    payload: RegisterRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserPublic:
    validate_origin_and_fetch_site(request, settings)
    enforce_rate_limit(
        request=request,
        bucket="auth_register",
        max_requests=settings.portal_auth_rate_limit_max,
        window_seconds=settings.portal_auth_rate_limit_window_seconds,
    )
    _set_no_store(response)
    return await register_user(db=db, payload=payload)


@router.post("/login", response_model=LoginResponse, status_code=status.HTTP_200_OK)
async def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> LoginResponse:
    validate_origin_and_fetch_site(request, settings)
    enforce_rate_limit(
        request=request,
        bucket="auth_login",
        max_requests=settings.portal_auth_rate_limit_max,
        window_seconds=settings.portal_auth_rate_limit_window_seconds,
    )
    existing_token = request.cookies.get(settings.portal_session_cookie_name)
    login_result = await authenticate_and_create_session(
        db=db,
        payload=payload,
        settings=settings,
        existing_session_token=existing_token,
        user_agent=request.headers.get("User-Agent"),
    )

    response.set_cookie(
        key=settings.portal_session_cookie_name,
        value=login_result.raw_session_token,
        max_age=settings.portal_session_ttl_seconds,
        path="/",
        secure=settings.portal_cookie_secure,
        httponly=True,
        samesite=settings.portal_cookie_samesite,
    )
    _set_no_store(response)
    return LoginResponse(user=login_result.user, csrf_token=login_result.raw_csrf_token)


@router.get("/me", response_model=UserPublic, status_code=status.HTTP_200_OK)
async def get_me(
    response: Response,
    auth: Annotated[AuthenticatedSession, Depends(get_current_session)],
) -> UserPublic:
    _set_no_store(response)
    return UserPublic(
        id=auth.user.id,
        email=str(auth.user.email),
        preferred_language=Language(auth.user.preferred_language),
    )


@router.get("/csrf", response_model=CsrfTokenResponse, status_code=status.HTTP_200_OK)
async def get_csrf_token(
    response: Response,
    auth: Annotated[AuthenticatedSession, Depends(get_current_session)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CsrfTokenResponse:
    """Issue/rotate a session-bound CSRF token (raw token returned once; hash stored in DB)."""
    _set_no_store(response)
    raw_csrf = await rotate_csrf_token(db=db, auth=auth, settings=settings)
    return CsrfTokenResponse(csrf_token=raw_csrf)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    auth: Annotated[AuthenticatedSession, Depends(require_csrf_session)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    await revoke_session(db=db, auth=auth)
    response.delete_cookie(
        key=settings.portal_session_cookie_name,
        path="/",
        secure=settings.portal_cookie_secure,
        httponly=True,
        samesite=settings.portal_cookie_samesite,
    )
    _set_no_store(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
