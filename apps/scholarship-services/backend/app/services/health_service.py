"""Health and readiness probe service for the Scholarship Services backend."""

from app.core.config import get_settings
from app.db.session import check_database_ready
from shared.schemas.common import HealthResponse, ReadinessResponse


def get_liveness() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(status="ok", service=settings.service_name)


async def get_readiness() -> tuple[bool, ReadinessResponse]:
    settings = get_settings()
    ready, checks = await check_database_ready()
    response = ReadinessResponse(
        status="ready" if ready else "degraded",
        service=settings.service_name,
        checks=checks,
    )
    return ready, response
