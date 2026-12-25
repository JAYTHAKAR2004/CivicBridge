"""FastAPI application factory for the CivicBridge Citizen Portal backend."""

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
    logger.info("Citizen Portal backend starting", extra={"extra_data": {"env": settings.portal_env}})
    yield
    await dispose_engine()
    logger.info("Citizen Portal backend stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(
        service_name=settings.service_name,
        level=settings.portal_log_level,
        env=settings.portal_env,
    )

    docs_enabled = not settings.is_production
    app = FastAPI(
        title="CivicBridge Citizen Portal API",
        version="0.1.0",
        description="Foundation backend service for CivicBridge Citizen Portal (Phase A).",
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "X-CSRF-Token", "X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
