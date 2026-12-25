"""Hybrid RAG Retrieval orchestration service (Phase C5).

Combines PostgreSQL `ts_rank_cd` (BM25-like lexical approximation, NOT true
Okapi BM25) with optional 768-dim pgvector cosine retrieval using deterministic
Reciprocal Rank Fusion (RRF) and source-aware tier ordering.

Gracefully degrades to `bm25_only` whenever no embedding provider is configured,
the provider fails, dimension validation fails, or embeddings are missing for
the active `(model_name, model_version)`.
"""

import logging
import time
from datetime import UTC, datetime
from typing import Literal

from app.repositories.retrieval_repository import (
    RetrievalQueryFilters,
    ScholarshipRetrievalRepository,
)
from app.schemas.retrieval import (
    RetrievalResultItemSchema,
    RetrievalSearchRequest,
    RetrievalSearchResponse,
)
from app.services.retrieval.embeddings import EmbeddingError, EmbeddingProvider
from app.services.retrieval.ranking import RankingPolicy, fuse_and_rank
from shared.common.enums import Language

logger = logging.getLogger(__name__)


class HybridRetrievalService:
    """Coordinates lexical retrieval, optional vector retrieval, and RRF ranking."""

    def __init__(
        self,
        repository: ScholarshipRetrievalRepository,
        embedding_provider: EmbeddingProvider,
        *,
        rrf_k: int = 60,
        candidate_multiplier: int = 3,
    ) -> None:
        self._repository = repository
        self._embedding_provider = embedding_provider
        self._policy = RankingPolicy(rrf_k=rrf_k)
        self._candidate_multiplier = max(1, candidate_multiplier)

    async def search(self, request: RetrievalSearchRequest) -> RetrievalSearchResponse:
        started = time.perf_counter()
        filters = RetrievalQueryFilters(
            query=request.query,
            language=request.language.value,
            scheme_code=request.scheme_code,
            document_code=request.document_code,
            verification_status=(
                request.verification_status.value if request.verification_status else None
            ),
            coverage=request.filters.coverage.value if request.filters and request.filters.coverage else None,
            education_level=(
                request.filters.education_level.value
                if request.filters and request.filters.education_level
                else None
            ),
            category=(
                request.filters.category.value if request.filters and request.filters.category else None
            ),
            include_stale=request.filters.include_stale if request.filters else False,
        )
        candidate_limit = max(request.top_k * self._candidate_multiplier, request.top_k)

        lexical_candidates, lexical_match_mode = await self._repository.search_lexical(
            filters, limit=candidate_limit
        )

        vector_candidates = []
        retrieval_method: Literal["hybrid", "bm25_only"] = "bm25_only"
        vector_unavailable_reason: str | None = None
        active_model: str | None = None
        active_version: str | None = None

        if not self._embedding_provider.is_enabled:
            vector_unavailable_reason = "embedding_provider_disabled"
        else:
            model_name = self._embedding_provider.model_name
            model_version = self._embedding_provider.model_version
            embedding_count = await self._repository.count_embeddings_for_model(
                model_name=model_name, model_version=model_version
            )
            if embedding_count == 0:
                vector_unavailable_reason = "embeddings_not_available_for_model"
            else:
                try:
                    query_vectors = await self._embedding_provider.embed_texts([request.query])
                    vector_candidates = await self._repository.search_vector(
                        filters,
                        query_vector=query_vectors[0],
                        model_name=model_name,
                        model_version=model_version,
                        limit=candidate_limit,
                    )
                    retrieval_method = "hybrid"
                    active_model = model_name
                    active_version = model_version
                except EmbeddingError as exc:
                    vector_unavailable_reason = "embedding_provider_error"
                    logger.warning(
                        "Vector retrieval unavailable; falling back to lexical search",
                        extra={"extra_data": {"error_type": type(exc).__name__}},
                    )

        fused = fuse_and_rank(
            lexical_results=lexical_candidates,
            vector_results=vector_candidates,
            now=datetime.now(UTC),
            top_k=request.top_k,
            policy=self._policy,
        )

        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            "Retrieval search completed",
            extra={
                "extra_data": {
                    "retrieval_method": retrieval_method,
                    "lexical_match_mode": lexical_match_mode,
                    "language": request.language.value,
                    "top_k": request.top_k,
                    "query_length": len(request.query),
                    "lexical_count": len(lexical_candidates),
                    "vector_count": len(vector_candidates),
                    "result_count": len(fused),
                    "latency_ms": latency_ms,
                }
            },
        )

        return RetrievalSearchResponse(
            query=request.query,
            language=request.language,
            retrieval_method=retrieval_method,
            lexical_match_mode=lexical_match_mode,
            vector_unavailable_reason=vector_unavailable_reason,
            embedding_model=active_model,
            embedding_version=active_version,
            rrf_k=self._policy.rrf_k,
            total_results=len(fused),
            results=[
                RetrievalResultItemSchema(
                    chunk_id=item.chunk_key,
                    scheme_code=item.scheme_code,
                    scheme_name=item.scheme_name,
                    document_code=item.document_code,
                    chunk_type=item.chunk_type,
                    section_heading=item.section_heading,
                    language=Language(item.language),
                    content=item.content,
                    source_reference=item.source_reference,
                    source_type=item.source_type,
                    verification_status=item.verification_status,
                    last_verified_at=item.last_verified_at,
                    is_stale=item.is_stale,
                    bm25_rank=item.bm25_rank,
                    bm25_score=item.bm25_score,
                    vector_rank=item.vector_rank,
                    vector_score=item.vector_score,
                    rrf_score=item.rrf_score,
                    source_tier=item.source_tier,
                    final_rank=item.final_rank,
                )
                for item in fused
            ],
        )
