"""Health and readiness endpoints (root aliases + /api/v1 routes)."""

from fastapi import APIRouter, Response, status

from app.services.health_service import get_liveness, get_readiness
from shared.schemas.common import HealthResponse, ReadinessResponse

v1_health_router = APIRouter(prefix="/health", tags=["health"])
root_health_router = APIRouter(tags=["health"])


@v1_health_router.get("/live", response_model=HealthResponse, status_code=status.HTTP_200_OK)
@root_health_router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def liveness_check() -> HealthResponse:
    return get_liveness()


@v1_health_router.get(
    "/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
@root_health_router.get(
    "/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
async def readiness_check(response: Response) -> ReadinessResponse:
    is_ready, payload = await get_readiness()
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return payload
