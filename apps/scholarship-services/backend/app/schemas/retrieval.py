"""Strict Pydantic v2 request/response schemas for Hybrid Retrieval (Phase C5)."""

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from app.repositories.scholarship_repository import DiscoverableStatus
from shared.common.constants import (
    DEFAULT_SEARCH_TOP_K,
    MAX_QUERY_CHARS,
    MAX_SEARCH_TOP_K,
    MIN_SEARCH_TOP_K,
)
from shared.common.enums import Coverage, EducationLevel, Language, ScholarshipCategory
from shared.schemas.common import StrictBaseModel


class RetrievalFiltersSchema(StrictBaseModel):
    """Optional structured metadata filters nested inside search requests."""

    coverage: Coverage | None = None
    education_level: EducationLevel | None = None
    category: ScholarshipCategory | None = None
    include_stale: bool = False


class RetrievalSearchRequest(StrictBaseModel):
    """Strict request contract for `POST /api/v1/retrieval/search`."""

    query: str = Field(min_length=2, max_length=MAX_QUERY_CHARS)
    language: Language = Language.EN
    top_k: int = Field(
        default=DEFAULT_SEARCH_TOP_K,
        ge=MIN_SEARCH_TOP_K,
        le=MAX_SEARCH_TOP_K,
    )
    scheme_code: str | None = Field(default=None, min_length=1, max_length=128)
    document_code: str | None = Field(default=None, min_length=1, max_length=128)
    verification_status: DiscoverableStatus | None = None
    filters: RetrievalFiltersSchema | None = None

    @field_validator("query")
    @classmethod
    def _reject_blank_query(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("query must contain at least 2 non-whitespace characters.")
        return stripped


class RetrievalResultItemSchema(StrictBaseModel):
    """Public retrieval result chunk (no internal database UUIDs)."""

    chunk_id: str
    scheme_code: str
    scheme_name: str
    document_code: str | None = None
    chunk_type: str
    section_heading: str | None = None
    language: Language
    content: str
    source_reference: str
    source_type: str
    verification_status: str
    last_verified_at: datetime
    is_stale: bool
    bm25_rank: int | None = None
    bm25_score: float | None = None
    vector_rank: int | None = None
    vector_score: float | None = None
    rrf_score: float
    source_tier: int
    final_rank: int


class RetrievalSearchResponse(StrictBaseModel):
    """Hybrid / lexical retrieval response with explicit degradation signaling."""

    query: str
    language: Language
    retrieval_method: Literal["hybrid", "bm25_only"]
    lexical_engine: str = "postgresql_ts_rank_cd"
    lexical_match_mode: Literal["strict_and", "or_fallback"] = "strict_and"
    vector_unavailable_reason: str | None = None
    embedding_model: str | None = None
    embedding_version: str | None = None
    rrf_k: int
    total_results: int
    results: list[RetrievalResultItemSchema]
