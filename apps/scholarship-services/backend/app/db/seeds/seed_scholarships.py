"""Idempotent PostgreSQL seeder and CLI runner for official CivicBridge schemes.

Usage:
    python -m app.db.seeds.seed_scholarships
"""

import asyncio
import logging
import uuid
from dataclasses import asdict, dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import configure_logging
from app.db.seeds.official_sources import (
    OFFICIAL_SOURCES,
    SEED_SCHEMES,
    DocumentSeed,
    RuleGroupSeed,
    RuleSeed,
    SchemeSeed,
    SourceSeed,
)
from app.db.session import dispose_engine, get_session_factory
from app.models.scholarships import (
    EligibilityRule,
    EligibilityRuleGroup,
    ScholarshipDocument,
    ScholarshipScheme,
    ScholarshipSource,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SeedSummary:
    sources_inserted: int
    sources_updated: int
    schemes_inserted: int
    schemes_updated: int
    groups_inserted: int
    groups_updated: int
    rules_inserted: int
    rules_updated: int
    documents_inserted: int
    documents_updated: int


async def _upsert_source(session: AsyncSession, seed: SourceSeed) -> tuple[ScholarshipSource, bool]:
    existing = (
        await session.execute(
            select(ScholarshipSource).where(ScholarshipSource.official_url == seed.official_url)
        )
    ).scalar_one_or_none()
    if existing is None:
        row = ScholarshipSource(
            portal_name=seed.portal_name,
            authority=seed.authority,
            official_url=seed.official_url,
            source_type=seed.source_type,
            last_verified_at=seed.last_verified_at,
            is_active=True,
        )
        session.add(row)
        await session.flush()
        return row, True

    existing.portal_name = seed.portal_name
    existing.authority = seed.authority
    existing.source_type = seed.source_type
    existing.last_verified_at = seed.last_verified_at
    existing.is_active = True
    await session.flush()
    return existing, False


async def _upsert_scheme(
    session: AsyncSession,
    seed: SchemeSeed,
    primary_source_id: uuid.UUID,
) -> tuple[ScholarshipScheme, bool]:
    existing = (
        await session.execute(
            select(ScholarshipScheme).where(ScholarshipScheme.scheme_code == seed.scheme_code)
        )
    ).scalar_one_or_none()
    if existing is None:
        row = ScholarshipScheme(
            scheme_code=seed.scheme_code,
            name=seed.name,
            localized_names=seed.localized_names,
            provider=seed.provider,
            coverage=seed.coverage,
            categories=seed.categories,
            education_levels=seed.education_levels,
            financial_benefits=seed.financial_benefits,
            summary=seed.summary,
            localized_summaries=seed.localized_summaries,
            application_steps=seed.application_steps,
            application_start=seed.application_start,
            application_deadline=seed.application_deadline,
            deadline_status=seed.deadline_status,
            official_scheme_url=seed.official_scheme_url,
            official_application_url=seed.official_application_url,
            primary_source_id=primary_source_id,
            verification_status=seed.verification_status,
            last_verified_at=seed.last_verified_at,
        )
        session.add(row)
        await session.flush()
        return row, True

    existing.name = seed.name
    existing.localized_names = seed.localized_names
    existing.provider = seed.provider
    existing.coverage = seed.coverage
    existing.categories = seed.categories
    existing.education_levels = seed.education_levels
    existing.financial_benefits = seed.financial_benefits
    existing.summary = seed.summary
    existing.localized_summaries = seed.localized_summaries
    existing.application_steps = seed.application_steps
    existing.application_start = seed.application_start
    existing.application_deadline = seed.application_deadline
    existing.deadline_status = seed.deadline_status
    existing.official_scheme_url = seed.official_scheme_url
    existing.official_application_url = seed.official_application_url
    existing.primary_source_id = primary_source_id
    existing.verification_status = seed.verification_status
    existing.last_verified_at = seed.last_verified_at
    await session.flush()
    return existing, False


async def _upsert_group(
    session: AsyncSession,
    scheme_id: uuid.UUID,
    seed: RuleGroupSeed,
) -> tuple[EligibilityRuleGroup, bool]:
    existing = (
        await session.execute(
            select(EligibilityRuleGroup).where(
                EligibilityRuleGroup.scheme_id == scheme_id,
                EligibilityRuleGroup.group_code == seed.group_code,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        row = EligibilityRuleGroup(
            scheme_id=scheme_id,
            group_code=seed.group_code,
            condition_type=seed.condition_type,
            is_mandatory=seed.is_mandatory,
            description=seed.description,
            display_order=seed.display_order,
        )
        session.add(row)
        await session.flush()
        return row, True

    existing.condition_type = seed.condition_type
    existing.is_mandatory = seed.is_mandatory
    existing.description = seed.description
    existing.display_order = seed.display_order
    await session.flush()
    return existing, False


async def _upsert_rule(
    session: AsyncSession,
    scheme_id: uuid.UUID,
    rule_group_id: uuid.UUID,
    source_id: uuid.UUID,
    seed: RuleSeed,
) -> tuple[EligibilityRule, bool]:
    existing = (
        await session.execute(
            select(EligibilityRule).where(
                EligibilityRule.scheme_id == scheme_id,
                EligibilityRule.rule_code == seed.rule_code,
                EligibilityRule.rule_version == seed.rule_version,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        row = EligibilityRule(
            scheme_id=scheme_id,
            rule_group_id=rule_group_id,
            rule_code=seed.rule_code,
            profile_field=seed.profile_field,
            operator=seed.operator,
            expected_value=seed.expected_value,
            is_mandatory=seed.is_mandatory,
            description=seed.description,
            exception_notes=seed.exception_notes,
            source_id=source_id,
            rule_version=seed.rule_version,
            is_active=seed.is_active,
            last_verified_at=seed.last_verified_at,
        )
        session.add(row)
        await session.flush()
        return row, True

    existing.rule_group_id = rule_group_id
    existing.profile_field = seed.profile_field
    existing.operator = seed.operator
    existing.expected_value = seed.expected_value
    existing.is_mandatory = seed.is_mandatory
    existing.description = seed.description
    existing.exception_notes = seed.exception_notes
    existing.source_id = source_id
    existing.is_active = seed.is_active
    existing.last_verified_at = seed.last_verified_at
    await session.flush()
    return existing, False


async def _upsert_document(
    session: AsyncSession,
    scheme_id: uuid.UUID,
    source_id: uuid.UUID,
    seed: DocumentSeed,
) -> tuple[ScholarshipDocument, bool]:
    existing = (
        await session.execute(
            select(ScholarshipDocument).where(
                ScholarshipDocument.scheme_id == scheme_id,
                ScholarshipDocument.document_code == seed.document_code,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        row = ScholarshipDocument(
            scheme_id=scheme_id,
            document_code=seed.document_code,
            document_name=seed.document_name,
            localized_names=seed.localized_names,
            is_mandatory=seed.is_mandatory,
            condition_note=seed.condition_note,
            purpose=seed.purpose,
            official_instruction_ref=seed.official_instruction_ref,
            source_id=source_id,
            last_verified_at=seed.last_verified_at,
        )
        session.add(row)
        await session.flush()
        return row, True

    existing.document_name = seed.document_name
    existing.localized_names = seed.localized_names
    existing.is_mandatory = seed.is_mandatory
    existing.condition_note = seed.condition_note
    existing.purpose = seed.purpose
    existing.official_instruction_ref = seed.official_instruction_ref
    existing.source_id = source_id
    existing.last_verified_at = seed.last_verified_at
    await session.flush()
    return existing, False


async def seed_official_scholarships(
    session: AsyncSession,
    *,
    sources: tuple[SourceSeed, ...] = OFFICIAL_SOURCES,
    schemes: tuple[SchemeSeed, ...] = SEED_SCHEMES,
) -> SeedSummary:
    """Insert or update official scholarship records idempotently inside the caller's session."""
    source_ids: dict[str, uuid.UUID] = {}
    counts = {
        "sources_inserted": 0,
        "sources_updated": 0,
        "schemes_inserted": 0,
        "schemes_updated": 0,
        "groups_inserted": 0,
        "groups_updated": 0,
        "rules_inserted": 0,
        "rules_updated": 0,
        "documents_inserted": 0,
        "documents_updated": 0,
    }

    for src_seed in sources:
        src_row, inserted = await _upsert_source(session, src_seed)
        source_ids[src_seed.key] = src_row.id
        counts["sources_inserted" if inserted else "sources_updated"] += 1

    for scheme_seed in schemes:
        scheme_row, inserted = await _upsert_scheme(
            session, scheme_seed, source_ids[scheme_seed.primary_source_key]
        )
        counts["schemes_inserted" if inserted else "schemes_updated"] += 1

        for group_seed in scheme_seed.rule_groups:
            group_row, g_inserted = await _upsert_group(session, scheme_row.id, group_seed)
            counts["groups_inserted" if g_inserted else "groups_updated"] += 1

            for rule_seed in group_seed.rules:
                _, r_inserted = await _upsert_rule(
                    session,
                    scheme_row.id,
                    group_row.id,
                    source_ids[rule_seed.source_key],
                    rule_seed,
                )
                counts["rules_inserted" if r_inserted else "rules_updated"] += 1

        for doc_seed in scheme_seed.documents:
            _, d_inserted = await _upsert_document(
                session,
                scheme_row.id,
                source_ids[doc_seed.source_key],
                doc_seed,
            )
            counts["documents_inserted" if d_inserted else "documents_updated"] += 1

    return SeedSummary(**counts)


async def _run_cli() -> None:
    configure_logging(service_name="scholarship-services-seed", level="INFO")
    session_factory = get_session_factory()
    try:
        async with session_factory() as session, session.begin():
            summary = await seed_official_scholarships(session)
        logger.info(
            "Official scholarship seed completed",
            extra={"extra_data": asdict(summary)},
        )
    finally:
        await dispose_engine()


def main() -> None:
    asyncio.run(_run_cli())


if __name__ == "__main__":
    main()
