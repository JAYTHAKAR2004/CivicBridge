"""Idempotent ingestion CLI turning curated official DB records into retrieval chunks.

Usage:
    python -m app.db.seeds.ingest_chunks
"""

import asyncio
import logging
import uuid
from dataclasses import asdict, dataclass

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import dispose_engine, get_session_factory
from app.models.scholarships import (
    EMBEDDING_DIMENSION,
    EligibilityRule,
    EligibilityRuleGroup,
    ScholarshipChunk,
    ScholarshipDocument,
    ScholarshipEmbedding,
    ScholarshipScheme,
    ScholarshipSource,
)
from app.services.retrieval.chunker import build_scheme_chunks
from app.services.retrieval.embeddings import (
    DEFAULT_EMBEDDING_BATCH_SIZE,
    EmbeddingProvider,
    build_embedding_provider,
    validate_embedding_vector,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class IngestionSummary:
    schemes_processed: int
    draft_schemes_skipped: int
    chunks_inserted: int
    chunks_updated: int
    chunks_unchanged: int
    chunks_deleted: int
    embeddings_created: int
    embeddings_skipped: int


async def ingest_scholarship_chunks(
    session: AsyncSession,
    *,
    embedding_provider: EmbeddingProvider | None = None,
    language: str = "en",
    chunk_size_chars: int = 900,
    chunk_overlap_chars: int = 120,
    embedding_batch_size: int = DEFAULT_EMBEDDING_BATCH_SIZE,
) -> IngestionSummary:
    """Deterministically ingest non-draft scheme content into `scholarship_chunks`.

    When an enabled `embedding_provider` is passed, creates embeddings ONLY for
    chunks missing a vector for `(model_name, model_version)` or whose content changed.
    """
    counts = {
        "schemes_processed": 0,
        "draft_schemes_skipped": 0,
        "chunks_inserted": 0,
        "chunks_updated": 0,
        "chunks_unchanged": 0,
        "chunks_deleted": 0,
        "embeddings_created": 0,
        "embeddings_skipped": 0,
    }

    schemes = list((await session.execute(select(ScholarshipScheme))).scalars().all())
    chunks_needing_embeddings: list[ScholarshipChunk] = []

    for scheme in schemes:
        if scheme.verification_status == "draft":
            counts["draft_schemes_skipped"] += 1
            del_res = await session.execute(
                delete(ScholarshipChunk).where(ScholarshipChunk.scheme_id == scheme.id)
            )
            counts["chunks_deleted"] += int(del_res.rowcount or 0)
            continue

        counts["schemes_processed"] += 1

        groups = list(
            (
                await session.execute(
                    select(EligibilityRuleGroup)
                    .where(EligibilityRuleGroup.scheme_id == scheme.id)
                    .order_by(
                        EligibilityRuleGroup.display_order.asc(),
                        EligibilityRuleGroup.group_code.asc(),
                    )
                )
            )
            .scalars()
            .all()
        )
        rule_rows = (
            await session.execute(
                select(EligibilityRule, ScholarshipSource.official_url)
                .join(ScholarshipSource, EligibilityRule.source_id == ScholarshipSource.id)
                .where(
                    EligibilityRule.scheme_id == scheme.id,
                    EligibilityRule.is_active.is_(True),
                )
                .order_by(EligibilityRule.rule_code.asc(), EligibilityRule.rule_version.asc())
            )
        ).all()
        rules_by_group: dict[uuid.UUID, list[dict]] = {g.id: [] for g in groups}
        for r, source_url in rule_rows:
            if r.rule_group_id in rules_by_group:
                rules_by_group[r.rule_group_id].append(
                    {
                        "description": r.description,
                        "profile_field": r.profile_field,
                        "operator": r.operator,
                        "expected_value": r.expected_value,
                        "exception_notes": r.exception_notes,
                        "source_id": r.source_id,
                        "source_reference": source_url,
                    }
                )
        serialized_groups = [
            {
                "group_code": g.group_code,
                "condition_type": g.condition_type,
                "description": g.description,
                "rules": rules_by_group[g.id],
            }
            for g in groups
        ]

        docs = list(
            (
                await session.execute(
                    select(ScholarshipDocument)
                    .where(ScholarshipDocument.scheme_id == scheme.id)
                    .order_by(
                        ScholarshipDocument.is_mandatory.desc(),
                        ScholarshipDocument.document_code.asc(),
                    )
                )
            )
            .scalars()
            .all()
        )
        serialized_docs = [
            {
                "document_code": d.document_code,
                "document_name": d.document_name,
                "is_mandatory": d.is_mandatory,
                "purpose": d.purpose,
                "condition_note": d.condition_note,
                "official_instruction_ref": d.official_instruction_ref,
                "source_id": d.source_id,
            }
            for d in docs
        ]

        drafts = build_scheme_chunks(
            scheme_id=scheme.id,
            scheme_code=scheme.scheme_code,
            scheme_name=scheme.name,
            provider=scheme.provider,
            coverage=scheme.coverage,
            categories=list(scheme.categories),
            education_levels=list(scheme.education_levels),
            summary=scheme.summary,
            financial_benefits=dict(scheme.financial_benefits),
            official_scheme_url=scheme.official_scheme_url,
            official_application_url=scheme.official_application_url,
            deadline_status=scheme.deadline_status,
            application_deadline=scheme.application_deadline,
            verification_status=scheme.verification_status,
            primary_source_id=scheme.primary_source_id,
            rule_groups=serialized_groups,
            documents=serialized_docs,
            language=language,
            chunk_size_chars=chunk_size_chars,
            chunk_overlap_chars=chunk_overlap_chars,
        )

        existing_rows = list(
            (
                await session.execute(
                    select(ScholarshipChunk).where(
                        ScholarshipChunk.scheme_id == scheme.id,
                        ScholarshipChunk.language == language,
                    )
                )
            )
            .scalars()
            .all()
        )
        existing_by_key = {row.chunk_key: row for row in existing_rows}
        desired_keys = {draft.chunk_key for draft in drafts}

        # Delete obsolete chunks for this scheme/language.
        for obsolete_key, obsolete_row in existing_by_key.items():
            if obsolete_key not in desired_keys:
                await session.delete(obsolete_row)
                counts["chunks_deleted"] += 1

        for draft in drafts:
            existing = existing_by_key.get(draft.chunk_key)
            if existing is None:
                row = ScholarshipChunk(
                    chunk_key=draft.chunk_key,
                    scheme_id=draft.scheme_id,
                    source_id=draft.source_id,
                    document_code=draft.document_code,
                    section_heading=draft.section_heading,
                    chunk_index=draft.chunk_index,
                    chunk_type=draft.chunk_type,
                    language=draft.language,
                    content=draft.content,
                    content_sha256=draft.content_sha256,
                )
                session.add(row)
                await session.flush()
                counts["chunks_inserted"] += 1
                chunks_needing_embeddings.append(row)
            elif (
                existing.content_sha256 != draft.content_sha256
                or existing.source_id != draft.source_id
                or existing.section_heading != draft.section_heading
                or existing.document_code != draft.document_code
            ):
                content_changed = existing.content_sha256 != draft.content_sha256
                existing.source_id = draft.source_id
                existing.document_code = draft.document_code
                existing.section_heading = draft.section_heading
                existing.chunk_index = draft.chunk_index
                existing.chunk_type = draft.chunk_type
                existing.content = draft.content
                existing.content_sha256 = draft.content_sha256
                await session.flush()
                if content_changed:
                    # Drop old embeddings for this chunk so stale vectors are never reused.
                    await session.execute(
                        delete(ScholarshipEmbedding).where(
                            ScholarshipEmbedding.chunk_id == existing.id
                        )
                    )
                    chunks_needing_embeddings.append(existing)
                counts["chunks_updated"] += 1
            else:
                counts["chunks_unchanged"] += 1
                if embedding_provider is not None and embedding_provider.is_enabled:
                    chunks_needing_embeddings.append(existing)

    # Generate embeddings only when provider is enabled AND vector for (model, version) is absent.
    if embedding_provider is not None and embedding_provider.is_enabled and chunks_needing_embeddings:
        missing_rows: list[ScholarshipChunk] = []
        for chunk_row in chunks_needing_embeddings:
            exists = (
                await session.execute(
                    select(ScholarshipEmbedding.id).where(
                        ScholarshipEmbedding.chunk_id == chunk_row.id,
                        ScholarshipEmbedding.embedding_model == embedding_provider.model_name,
                        ScholarshipEmbedding.embedding_version == embedding_provider.model_version,
                    )
                )
            ).scalar_one_or_none()
            if exists is None:
                missing_rows.append(chunk_row)
            else:
                counts["embeddings_skipped"] += 1

        if missing_rows:
            if embedding_batch_size < 1:
                raise ValueError("embedding_batch_size must be >= 1.")
            for start in range(0, len(missing_rows), embedding_batch_size):
                batch_rows = missing_rows[start : start + embedding_batch_size]
                vectors = await embedding_provider.embed_texts([r.content for r in batch_rows])
                if len(vectors) != len(batch_rows):
                    raise RuntimeError("Embedding count did not match batch chunk count.")
                for chunk_row, raw_vec in zip(batch_rows, vectors, strict=True):
                    validated = validate_embedding_vector(raw_vec, EMBEDDING_DIMENSION)
                    session.add(
                        ScholarshipEmbedding(
                            chunk_id=chunk_row.id,
                            embedding_model=embedding_provider.model_name,
                            embedding_version=embedding_provider.model_version,
                            embedding_dim=EMBEDDING_DIMENSION,
                            embedding=validated,
                        )
                    )
                    counts["embeddings_created"] += 1
                await session.flush()

    return IngestionSummary(**counts)


async def _run_cli() -> None:
    settings = get_settings()
    configure_logging(
        service_name="scholarship-services-ingest",
        level=settings.scholarships_log_level,
        env=settings.scholarships_env,
    )
    provider = build_embedding_provider(settings)
    session_factory = get_session_factory()
    try:
        async with session_factory() as session, session.begin():
            summary = await ingest_scholarship_chunks(
                session,
                embedding_provider=provider,
            )
        logger.info(
            "Scholarship chunk ingestion completed",
            extra={
                "extra_data": {
                    **asdict(summary),
                    "embedding_provider": provider.provider_name,
                }
            },
        )
    finally:
        await dispose_engine()


def main() -> None:
    asyncio.run(_run_cli())


if __name__ == "__main__":
    main()
