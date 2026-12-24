"""FastAPI application factory for the CivicBridge Scholarship Services backend."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.db.session import dispose_engine, get_session_factory
from app.services.assistant.conversation_manager import ConversationManager

logger = logging.getLogger(__name__)


async def _purge_expired_conversations_loop(interval_seconds: int) -> None:
    """Bounded periodic cleanup loop removing expired assistant conversations (C6-12)."""
    while True:
        try:
            await asyncio.sleep(interval_seconds)
            factory = get_session_factory()
            async with factory() as session:
                deleted = await ConversationManager(session).purge_expired()
                await session.commit()
            if deleted:
                logger.info(
                    "Purged expired assistant conversations",
                    extra={"extra_data": {"deleted_count": deleted}},
                )
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - never crash server on background cleanup failure
            logger.warning(
                "Expired assistant conversation cleanup failed",
                extra={"extra_data": {"error_type": type(exc).__name__}},
            )


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()

    logger.info(
        "Scholarship Services backend starting",
        extra={
            "extra_data": {
                "env": settings.scholarships_env,
            }
        },
    )

    cleanup_task: asyncio.Task[None] | None = None
    if settings.scholarships_env != "test":
        cleanup_task = asyncio.create_task(
            _purge_expired_conversations_loop(
                settings.scholarships_assistant_purge_interval_seconds
            )
        )

    try:
        yield
    finally:
        if cleanup_task is not None:
            cleanup_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await cleanup_task
        await dispose_engine()

    logger.info("Scholarship Services backend stopped")


def create_app() -> FastAPI:
    settings = get_settings()

    configure_logging(
        service_name=settings.service_name,
        level=settings.scholarships_log_level,
        env=settings.scholarships_env,
    )

    docs_enabled = not settings.is_production
    app = FastAPI(
        title="CivicBridge Scholarship Services API",
        version="0.1.0",
        description=("Foundation backend service for CivicBridge Scholarship Services (Phase A)."),
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
        lifespan=lifespan,
    )

    # Keep public discovery/retrieval/future-MCP CORS strictly credential-free.
    # Path-scoped assistant session cookies are validated explicitly inside /api/v1/assistant/*.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Accept",
            "X-Request-ID",
            "X-CSRF-Token",
        ],
        expose_headers=["X-Request-ID", "X-CSRF-Token"],
    )

    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(api_router)

    return app


app = create_app()
