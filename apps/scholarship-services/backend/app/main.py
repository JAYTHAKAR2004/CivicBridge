
"""FastAPI application factory for the CivicBridge Scholarship Services backend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.db.session import dispose_engine

logger = logging.getLogger(__name__)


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

    yield

    await dispose_engine()

    logger.info("Scholarship Services backend stopped")


def create_app() -> FastAPI:
    settings = get_settings()

    configure_logging(
        service_name=settings.service_name,
        level=settings.scholarships_log_level,
        env=settings.scholarships_env,
    )

    app = FastAPI(
        title="CivicBridge Scholarship Services API",
        version="0.1.0",
        description=(
            "Foundation backend service for CivicBridge "
            "Scholarship Services (Phase A)."
        ),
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