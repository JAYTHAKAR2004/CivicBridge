"""Hybrid RAG Retrieval endpoint (Phase C5)."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db_session
from app.repositories.retrieval_repository import ScholarshipRetrievalRepository
from app.schemas.retrieval import RetrievalSearchRequest, RetrievalSearchResponse
from app.services.retrieval.embeddings import build_embedding_provider
from app.services.retrieval_service import HybridRetrievalService

router = APIRouter(prefix="/retrieval", tags=["retrieval"])


def get_retrieval_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> HybridRetrievalService:
    settings = get_settings()
    provider = build_embedding_provider(settings)
    return HybridRetrievalService(
        repository=ScholarshipRetrievalRepository(session),
        embedding_provider=provider,
        rrf_k=settings.scholarships_rrf_k,
    )


@router.post(
    "/search",
    response_model=RetrievalSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Search verified scholarship knowledge chunks",
    description=(
        "Hybrid retrieval combining PostgreSQL `ts_rank_cd` (BM25-like lexical "
        "approximation, not true Okapi BM25) with optional 768-dim pgvector semantic "
        "search via deterministic Reciprocal Rank Fusion (RRF) and source-aware ranking. "
        "Degrades gracefully to `bm25_only` when no embedding provider is configured. "
        "Always excludes draft schemes."
    ),
)
async def search_scholarship_chunks(
    payload: RetrievalSearchRequest,
    service: Annotated[HybridRetrievalService, Depends(get_retrieval_service)],
) -> RetrievalSearchResponse:
    return await service.search(payload)
