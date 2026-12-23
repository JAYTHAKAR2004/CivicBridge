"""Top-level FastAPI router aggregation for Citizen Portal backend."""

from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.health import root_health_router, v1_health_router

api_router = APIRouter()
api_router.include_router(root_health_router)
api_router.include_router(v1_health_router, prefix="/api/v1")
api_router.include_router(auth_router, prefix="/api/v1")
