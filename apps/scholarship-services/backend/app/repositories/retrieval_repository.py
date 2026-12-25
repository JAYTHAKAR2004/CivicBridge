"""Parameterized PostgreSQL lexical (BM25-like) and pgvector retrieval repository."""

import re
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scholarships import (
    EMBEDDING_DIMENSION,
    ScholarshipChunk,
    ScholarshipEmbedding,
    ScholarshipScheme,
    ScholarshipSource,
)
from app.services.retrieval.chunker import normalize_text
from app.services.retrieval.embeddings import validate_embedding_vector
from app.services.retrieval.ranking import RankedCandidate


@dataclass(frozen=True, slots=True)
class RetrievalQueryFilters:
    query: str
    language: str = "en"
    scheme_code: str | None = None
    document_code: str | None = None
    verification_status: str | None = None
    coverage: str | None = None
    education_level: str | None = None
    category: str | None = None
    include_stale: bool = False


LexicalMatchMode = Literal["strict_and", "or_fallback"]

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def _ts_config_for_language(language: str) -> str:
    return "english" if language == "en" else "simple"


def _build_or_tsquery_expr(normalized_query: str) -> str | None:
    """Build a safe sanitized `tok1 | tok2` expression for OR fallback matching."""
    # Preserve order while deduplicating; exclude 1-char noise tokens.
    tokens = list(dict.fromkeys(tok for tok in _TOKEN_RE.findall(normalized_query) if len(tok) > 1))
    if len(tokens) < 2:
        return None
    # Bound token count to keep query plans predictable.
    return " | ".join(tokens[:24])


def _common_conditions(filters: RetrievalQueryFilters) -> list:
    conditions = [
        ScholarshipChunk.language == filters.language,
        # Hard security/integrity guard: draft schemes never enter public retrieval.
        ScholarshipScheme.verification_status != "draft",
    ]
    if filters.verification_status is not None:
        conditions.append(ScholarshipScheme.verification_status == filters.verification_status)
    elif filters.include_stale:
        conditions.append(ScholarshipScheme.verification_status.in_(("verified", "stale")))
    else:
        conditions.append(ScholarshipScheme.verification_status == "verified")

    if filters.scheme_code:
        conditions.append(ScholarshipScheme.scheme_code == filters.scheme_code.strip())
    if filters.document_code:
        conditions.append(ScholarshipChunk.document_code == filters.document_code.strip())
    if filters.coverage:
        conditions.append(ScholarshipScheme.coverage == filters.coverage)
    if filters.education_level:
        conditions.append(ScholarshipScheme.education_levels.contains([filters.education_level]))
    if filters.category:
        conditions.append(ScholarshipScheme.categories.contains([filters.category]))
    return conditions


class ScholarshipRetrievalRepository:
    """Async read-only retrieval queries over `scholarship_chunks` & `scholarship_embeddings`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _run_lexical_query(
        self, filters: RetrievalQueryFilters, *, ts_query, limit: int
    ) -> list[RankedCandidate]:
        rank_expr = func.ts_rank_cd(ScholarshipChunk.search_vector, ts_query)
        conditions = _common_conditions(filters)
        conditions.append(ScholarshipChunk.search_vector.op("@@")(ts_query))

        stmt = (
            select(
                ScholarshipChunk.chunk_key,
                ScholarshipScheme.scheme_code,
                ScholarshipScheme.name,
                ScholarshipChunk.document_code,
                ScholarshipChunk.chunk_type,
                ScholarshipChunk.section_heading,
                ScholarshipChunk.language,
                ScholarshipChunk.content,
                ScholarshipSource.official_url,
                ScholarshipSource.source_type,
                ScholarshipSource.is_active,
                ScholarshipScheme.verification_status,
                ScholarshipScheme.last_verified_at,
                rank_expr.label("score"),
            )
            .join(ScholarshipScheme, ScholarshipChunk.scheme_id == ScholarshipScheme.id)
            .join(ScholarshipSource, ScholarshipChunk.source_id == ScholarshipSource.id)
            .where(*conditions)
            .order_by(rank_expr.desc(), ScholarshipChunk.chunk_key.asc())
            .limit(limit)
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            RankedCandidate(
                chunk_key=row[0],
                scheme_code=row[1],
                scheme_name=row[2],
                document_code=row[3],
                chunk_type=row[4],
                section_heading=row[5],
                language=row[6],
                content=row[7],
                source_reference=row[8],
                source_type=row[9],
                source_is_active=bool(row[10]),
                verification_status=row[11],
                last_verified_at=row[12],
                score=round(float(row[13]), 6),
            )
            for row in rows
        ]

    async def search_lexical(
        self, filters: RetrievalQueryFilters, *, limit: int
    ) -> tuple[list[RankedCandidate], LexicalMatchMode]:
        """PostgreSQL `ts_rank_cd` BM25-like lexical approximation (NOT true Okapi BM25).

        Runs strict `websearch_to_tsquery` (AND / quoted phrase) first. For multi-term
        unquoted queries with zero strict hits, falls back to sanitized OR matching
        so natural-language questions still retrieve relevant official evidence.
        Returns `(candidates, lexical_match_mode)`.
        """
        normalized_query = normalize_text(filters.query)
        if not normalized_query:
            return [], "strict_and"

        ts_config = _ts_config_for_language(filters.language)
        strict_tsquery = func.websearch_to_tsquery(ts_config, normalized_query)
        hits = await self._run_lexical_query(filters, ts_query=strict_tsquery, limit=limit)
        if hits:
            return hits, "strict_and"

        if '"' not in normalized_query:
            or_expr = _build_or_tsquery_expr(normalized_query)
            if or_expr is not None:
                or_tsquery = func.to_tsquery(ts_config, or_expr)
                or_hits = await self._run_lexical_query(filters, ts_query=or_tsquery, limit=limit)
                if or_hits:
                    return or_hits, "or_fallback"
        return [], "strict_and"

    async def count_embeddings_for_model(self, *, model_name: str, model_version: str) -> int:
        stmt = (
            select(func.count())
            .select_from(ScholarshipEmbedding)
            .where(
                ScholarshipEmbedding.embedding_model == model_name,
                ScholarshipEmbedding.embedding_version == model_version,
                ScholarshipEmbedding.embedding_dim == EMBEDDING_DIMENSION,
            )
        )
        return int((await self._session.execute(stmt)).scalar_one())

    async def search_vector(
        self,
        filters: RetrievalQueryFilters,
        *,
        query_vector: list[float],
        model_name: str,
        model_version: str,
        limit: int,
    ) -> list[RankedCandidate]:
        """pgvector cosine similarity search strictly isolated by model & version."""
        validated_vec = validate_embedding_vector(query_vector, EMBEDDING_DIMENSION)
        distance_expr = ScholarshipEmbedding.embedding.cosine_distance(validated_vec)

        conditions = _common_conditions(filters)
        conditions.extend(
            [
                ScholarshipEmbedding.embedding_model == model_name,
                ScholarshipEmbedding.embedding_version == model_version,
                ScholarshipEmbedding.embedding_dim == EMBEDDING_DIMENSION,
            ]
        )

        stmt = (
            select(
                ScholarshipChunk.chunk_key,
                ScholarshipScheme.scheme_code,
                ScholarshipScheme.name,
                ScholarshipChunk.document_code,
                ScholarshipChunk.chunk_type,
                ScholarshipChunk.section_heading,
                ScholarshipChunk.language,
                ScholarshipChunk.content,
                ScholarshipSource.official_url,
                ScholarshipSource.source_type,
                ScholarshipSource.is_active,
                ScholarshipScheme.verification_status,
                ScholarshipScheme.last_verified_at,
                distance_expr.label("cosine_distance"),
            )
            .join(ScholarshipChunk, ScholarshipEmbedding.chunk_id == ScholarshipChunk.id)
            .join(ScholarshipScheme, ScholarshipChunk.scheme_id == ScholarshipScheme.id)
            .join(ScholarshipSource, ScholarshipChunk.source_id == ScholarshipSource.id)
            .where(*conditions)
            .order_by(distance_expr.asc(), ScholarshipChunk.chunk_key.asc())
            .limit(limit)
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            RankedCandidate(
                chunk_key=row[0],
                scheme_code=row[1],
                scheme_name=row[2],
                document_code=row[3],
                chunk_type=row[4],
                section_heading=row[5],
                language=row[6],
                content=row[7],
                source_reference=row[8],
                source_type=row[9],
                source_is_active=bool(row[10]),
                verification_status=row[11],
                last_verified_at=row[12],
                score=round(max(-1.0, min(1.0, 1.0 - float(row[13]))), 6),
            )
            for row in rows
        ]

    async def delete_chunks_for_draft_schemes(self) -> int:
        draft_ids = select(ScholarshipScheme.id).where(
            ScholarshipScheme.verification_status == "draft"
        )
        stmt = delete(ScholarshipChunk).where(ScholarshipChunk.scheme_id.in_(draft_ids))
        result = await self._session.execute(stmt)
        return int(result.rowcount or 0)
