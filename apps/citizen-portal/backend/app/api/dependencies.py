"""FastAPI authentication and CSRF dependencies for Citizen Portal routes."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.csrf import validate_csrf_token
from app.db.session import get_db_session
from app.services.auth_service import AuthenticatedSession, resolve_authenticated_session


async def get_current_session(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthenticatedSession:
    raw_token = request.cookies.get(settings.portal_session_cookie_name)
    return await resolve_authenticated_session(db=db, raw_session_token=raw_token, settings=settings)


async def require_csrf_session(
    request: Request,
    auth: Annotated[AuthenticatedSession, Depends(get_current_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthenticatedSession:
    validate_csrf_token(
        request=request,
        expected_csrf_token_hash=auth.session.csrf_token_hash,
        settings=settings,
    )
    return auth
