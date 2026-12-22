"""Health and readiness probe service for the Citizen Portal backend."""

from app.core.config import get_settings
from app.db.session import check_database_ready
from shared.schemas.common import HealthResponse, ReadinessResponse


def get_liveness() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(status="ok", service=settings.service_name)


async def get_readiness() -> tuple[bool, ReadinessResponse]:
    settings = get_settings()
    db_ok, db_detail = await check_database_ready()
    checks = {"database": db_detail}
    response = ReadinessResponse(
        status="ready" if db_ok else "degraded",
        service=settings.service_name,
        checks=checks,
    )
    return db_ok, response
