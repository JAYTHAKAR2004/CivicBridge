"""Authentication and DB-backed opaque session management service."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import logging

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import (
    generate_opaque_token,
    hash_password,
    hash_session_token,
    needs_password_rehash,
    summarize_user_agent,
    verify_dummy_password,
    verify_password,
)
from app.models.portal import User, UserSession
from app.schemas.auth import LoginRequest, RegisterRequest, UserPublic
from shared.common.enums import Language

logger = logging.getLogger(__name__)

_LAST_SEEN_UPDATE_INTERVAL = timedelta(seconds=60)


@dataclass(slots=True)
class AuthenticatedSession:
    user: User
    session: UserSession


@dataclass(slots=True)
class LoginResult:
    user: UserPublic
    raw_session_token: str
    raw_csrf_token: str


def _to_user_public(user: User) -> UserPublic:
    return UserPublic(
        id=user.id,
        email=str(user.email),
        preferred_language=Language(user.preferred_language),
    )


async def register_user(db: AsyncSession, payload: RegisterRequest) -> UserPublic:
    """Create a new user with an Argon2id password hash; handles concurrent duplicates safely."""
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        preferred_language=payload.preferred_language.value,
        is_active=True,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        logger.info("auth.register.duplicate")
        raise AppError(
            code="EMAIL_ALREADY_EXISTS",
            message="An account with this email address already exists.",
            status_code=status.HTTP_409_CONFLICT,
        ) from exc

    await db.refresh(user)
    logger.info("auth.register.success", extra={"extra_data": {"user_id": str(user.id)}})
    return _to_user_public(user)


async def authenticate_and_create_session(
    db: AsyncSession,
    payload: LoginRequest,
    settings: Settings,
    existing_session_token: str | None = None,
    user_agent: str | None = None,
) -> LoginResult:
    """Verify credentials with Argon2id and rotate into a brand-new DB-backed session."""
    stmt = select(User).where(User.email == payload.email)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if user is None:
        verify_dummy_password(payload.password)
        logger.info("auth.login.failure", extra={"extra_data": {"reason": "invalid_credentials"}})
        raise AppError(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if not user.is_active or not verify_password(user.password_hash, payload.password):
        logger.info("auth.login.failure", extra={"extra_data": {"reason": "invalid_credentials"}})
        raise AppError(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    now = datetime.now(UTC)

    # Upgrade Argon2id parameters transparently when needed.
    if needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    # Session fixation prevention: revoke any previously attached session cookie.
    if existing_session_token:
        old_hash = hash_session_token(existing_session_token, settings.portal_session_secret)
        old_stmt = select(UserSession).where(
            UserSession.token_hash == old_hash,
            UserSession.revoked_at.is_(None),
        )
        old_session = (await db.execute(old_stmt)).scalar_one_or_none()
        if old_session is not None:
            old_session.revoked_at = now

    raw_session_token = generate_opaque_token(32)
    raw_csrf_token = generate_opaque_token(32)

    new_session = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(raw_session_token, settings.portal_session_secret),
        csrf_token_hash=hash_session_token(raw_csrf_token, settings.portal_session_secret),
        created_at=now,
        expires_at=now + timedelta(seconds=settings.portal_session_ttl_seconds),
        revoked_at=None,
        last_seen_at=now,
        user_agent_summary=summarize_user_agent(user_agent),
    )
    db.add(new_session)
    await db.commit()

    logger.info(
        "auth.login.success",
        extra={"extra_data": {"user_id": str(user.id), "session_id": str(new_session.id)}},
    )
    return LoginResult(
        user=_to_user_public(user),
        raw_session_token=raw_session_token,
        raw_csrf_token=raw_csrf_token,
    )


async def resolve_authenticated_session(
    db: AsyncSession,
    raw_session_token: str | None,
    settings: Settings,
) -> AuthenticatedSession:
    """Validate an opaque session cookie against PostgreSQL (expiry, revocation, active user)."""
    if not raw_session_token:
        raise AppError(
            code="UNAUTHORIZED",
            message="Authentication required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    token_hash = hash_session_token(raw_session_token, settings.portal_session_secret)
    stmt = (
        select(UserSession, User)
        .join(User, UserSession.user_id == User.id)
        .where(UserSession.token_hash == token_hash)
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        raise AppError(
            code="UNAUTHORIZED",
            message="Authentication required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user_session, user = row
    now = datetime.now(UTC)

    if user_session.revoked_at is not None:
        raise AppError(
            code="SESSION_REVOKED",
            message="Session has been revoked. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    expires_at = user_session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        raise AppError(
            code="SESSION_EXPIRED",
            message="Session has expired. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if not user.is_active:
        raise AppError(
            code="UNAUTHORIZED",
            message="Authentication required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    last_seen = user_session.last_seen_at
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=UTC)
    if now - last_seen >= _LAST_SEEN_UPDATE_INTERVAL:
        user_session.last_seen_at = now
        await db.commit()

    return AuthenticatedSession(user=user, session=user_session)


async def rotate_csrf_token(
    db: AsyncSession,
    auth: AuthenticatedSession,
    settings: Settings,
) -> str:
    """Mint a fresh CSRF token bound to the current session (stores hash only)."""
    raw_csrf_token = generate_opaque_token(32)
    auth.session.csrf_token_hash = hash_session_token(raw_csrf_token, settings.portal_session_secret)
    await db.commit()
    return raw_csrf_token


async def revoke_session(db: AsyncSession, auth: AuthenticatedSession) -> None:
    """Revoke the active server-side session immediately."""
    auth.session.revoked_at = datetime.now(UTC)
    await db.commit()
    logger.info(
        "auth.logout.success",
        extra={"extra_data": {"user_id": str(auth.user.id), "session_id": str(auth.session.id)}},
    )
