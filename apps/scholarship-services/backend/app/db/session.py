"""Async SQLAlchemy engine, session factory, and database/extension readiness probe."""

import asyncio
import logging
import re
from collections.abc import AsyncGenerator
from functools import lru_cache
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

logger = logging.getLogger(__name__)

READINESS_TIMEOUT_SECONDS = 15.0
_UNSUPPORTED_ASYNCPG_QUERY_PARAMS: frozenset[str] = frozenset({"sslmode", "channel_binding"})


def _safe_database_error(exc: Exception) -> str:
    """Return a sanitized database error summary without leaking credentials or full URLs."""
    message = str(exc).replace("\n", " ").replace("\r", " ").strip()
    message = re.sub(
        r"(?i)\b(?:postgres(?:ql)?(?:\+\w+)?|sqlite(?:\+\w+)?)://[^\s\"']+",
        "[REDACTED_DB_URL]",
        message,
    )
    message = re.sub(
        r"(?i)(://[^:/@\s]+:)[^@\s]+(@)",
        r"\1[REDACTED]\2",
        message,
    )
    message = re.sub(
        r"(?i)(password\s*[=:]\s*)('[^']*'|\"[^\"]*\"|[^\s,;]+)",
        r"\1[REDACTED]",
        message,
    )
    return message[:500] or type(exc).__name__


def _prepare_async_engine_args(raw_url: str) -> tuple[URL, dict[str, Any]]:
    """Normalize PostgreSQL URLs for asyncpg while preserving required TLS settings.

    Neon connection strings often use `postgresql://` with `?sslmode=require&channel_binding=require`,
    which SQLAlchemy's asyncpg dialect rejects (`ModuleNotFoundError: psycopg` or
    `TypeError: unexpected keyword argument 'sslmode' / 'channel_binding'`).
    """
    url = make_url(raw_url)
    connect_args: dict[str, Any] = {}

    if url.drivername in ("postgresql", "postgres"):
        url = url.set(drivername="postgresql+asyncpg")

    if url.drivername == "postgresql+asyncpg":
        query = dict(url.query)
        sslmode = query.pop("sslmode", None)
        query.pop("channel_binding", None)

        if sslmode and "ssl" not in query:
            sslmode_val = sslmode[0] if isinstance(sslmode, (list, tuple)) else str(sslmode)
            if sslmode_val.lower() != "disable":
                connect_args["ssl"] = "require"

        for unsupported in _UNSUPPORTED_ASYNCPG_QUERY_PARAMS:
            query.pop(unsupported, None)

        url = url.set(query=query)

    return url, connect_args


@lru_cache
def get_engine() -> AsyncEngine:
    settings = get_settings()
    url, connect_args = _prepare_async_engine_args(settings.scholarships_database_url)
    return create_async_engine(
        url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=get_engine(),
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    session_factory = get_session_factory()
    async with session_factory() as session:
        yield session


async def check_database_ready() -> tuple[bool, dict[str, str]]:
    """Verify PostgreSQL connectivity and required pgvector extension presence."""
    try:
        engine = get_engine()
        async with asyncio.timeout(READINESS_TIMEOUT_SECONDS):
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
                ext_result = await conn.execute(
                    text("SELECT extname FROM pg_extension WHERE extname IN ('vector', 'pg_trgm')")
                )
                installed = {row[0] for row in ext_result.fetchall()}
        pgvector_ok = "vector" in installed
        checks = {
            "database": "ok",
            "pgvector": "ok" if pgvector_ok else "missing_extension",
            "pg_trgm": "ok" if "pg_trgm" in installed else "optional_missing",
        }
        if not pgvector_ok:
            logger.warning(
                "Scholarship Services database missing required pgvector extension",
                extra={"extra_data": {"checks": checks}},
            )
        return pgvector_ok, checks
    except Exception as exc:  # noqa: BLE001 - readiness probe must fail closed without crashing
        logger.warning(
            "Scholarship Services database readiness check failed",
            extra={
                "extra_data": {
                    "exception_type": type(exc).__name__,
                    "error": _safe_database_error(exc),
                    "timed_out": isinstance(exc, TimeoutError),
                    "timeout_seconds": READINESS_TIMEOUT_SECONDS,
                }
            },
        )
        return False, {"database": type(exc).__name__, "pgvector": "unknown"}


async def dispose_engine() -> None:
    if get_engine.cache_info().currsize > 0:
        await get_engine().dispose()
        get_session_factory.cache_clear()
        get_engine.cache_clear()
