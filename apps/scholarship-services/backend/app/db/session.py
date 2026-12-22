"""Async SQLAlchemy engine, session factory, and database/extension readiness probe."""

from collections.abc import AsyncGenerator
from functools import lru_cache

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings


@lru_cache
def get_engine() -> AsyncEngine:
    settings = get_settings()
    return create_async_engine(
        settings.scholarships_database_url,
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
        return pgvector_ok, checks
    except Exception as exc:  # pragma: no cover - requires live failure or mock
        return False, {"database": type(exc).__name__, "pgvector": "unknown"}


async def dispose_engine() -> None:
    if get_engine.cache_info().currsize > 0:
        await get_engine().dispose()
        get_session_factory.cache_clear()
        get_engine.cache_clear()
