"""Top-level FastAPI router aggregation for Scholarship Services backend."""

from fastapi import APIRouter

from app.api.v1.assistant import router as assistant_router
from app.api.v1.eligibility import router as eligibility_router
from app.api.v1.health import root_health_router, v1_health_router
from app.api.v1.retrieval import router as retrieval_router
from app.api.v1.scholarships import router as scholarships_router

api_router = APIRouter()
api_router.include_router(root_health_router)
api_router.include_router(v1_health_router, prefix="/api/v1")
api_router.include_router(scholarships_router, prefix="/api/v1")
api_router.include_router(eligibility_router, prefix="/api/v1")
api_router.include_router(retrieval_router, prefix="/api/v1")
api_router.include_router(assistant_router, prefix="/api/v1")
