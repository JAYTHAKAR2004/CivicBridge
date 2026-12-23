"""Read-only async SQLAlchemy repository for Scholarship Discovery (Phase C3).

All queries use parameterized SQLAlchemy expressions (no string interpolation),
escape LIKE wildcards, and exclude `draft` schemes from normal discovery results.
"""

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    Numeric,
    Text,
    and_,
    cast,
    func,
    or_,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scholarships import (
    EligibilityRule,
    EligibilityRuleGroup,
    ScholarshipDocument,
    ScholarshipScheme,
    ScholarshipSource,
)


class ScholarshipSortOption(StrEnum):
    NAME_ASC = "name_asc"
    NAME_DESC = "name_desc"
    DEADLINE_ASC = "deadline_asc"
    DEADLINE_DESC = "deadline_desc"
    VERIFIED_DESC = "verified_desc"
    INCOME_CEILING_ASC = "income_ceiling_asc"
    INCOME_CEILING_DESC = "income_ceiling_desc"


class DiscoverableStatus(StrEnum):
    """Non-draft verification statuses allowed in public discovery filters."""

    VERIFIED = "verified"
    STALE = "stale"
    ARCHIVED = "archived"


@dataclass(frozen=True, slots=True)
class ScholarshipListFilters:
    query: str | None = None
    education_level: str | None = None
    coverage: str | None = None
    category: str | None = None
    income_ceiling: Decimal | None = None
    status: DiscoverableStatus | None = None
    include_stale: bool = False
    sort: ScholarshipSortOption = ScholarshipSortOption.NAME_ASC
    page: int = 1
    page_size: int = 20


@dataclass(frozen=True, slots=True)
class DiscoverySourceRow:
    portal_name: str
    authority: str
    official_url: str
    source_type: str
    last_verified_at: datetime


@dataclass(frozen=True, slots=True)
class DiscoverySummaryRow:
    scheme_code: str
    name: str
    summary: str
    provider: str
    coverage: str
    categories: tuple[str, ...]
    education_levels: tuple[str, ...]
    financial_benefits: dict[str, Any]
    income_ceiling_inr: Decimal | None
    application_deadline: date | None
    deadline_status: str
    official_scheme_url: str
    official_application_url: str | None
    primary_source_url: str
    verification_status: str
    last_verified_at: datetime


@dataclass(frozen=True, slots=True)
class DiscoveryRuleRow:
    rule_code: str
    profile_field: str
    operator: str
    expected_value: Any
    is_mandatory: bool
    description: str
    exception_notes: str | None
    source_reference: str
    last_verified_at: datetime


@dataclass(frozen=True, slots=True)
class DiscoveryRuleGroupRow:
    group_code: str
    condition_type: str
    is_mandatory: bool
    display_order: int
    description: str | None
    rules: tuple[DiscoveryRuleRow, ...]


@dataclass(frozen=True, slots=True)
class DiscoveryDocumentRow:
    document_code: str
    document_name: str
    is_mandatory: bool
    condition_note: str | None
    purpose: str | None
    official_instruction_ref: str | None
    source_reference: str
    last_verified_at: datetime
    localized_names: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SchemeDocumentsRow:
    scheme_code: str
    name: str
    official_application_url: str | None
    application_steps: list[dict[str, Any]]
    verification_status: str
    last_verified_at: datetime
    documents: tuple[DiscoveryDocumentRow, ...]
    official_sources: tuple[DiscoverySourceRow, ...]


@dataclass(frozen=True, slots=True)
class DiscoveryDetailRow:
    scheme_code: str
    name: str
    summary: str
    provider: str
    coverage: str
    categories: tuple[str, ...]
    education_levels: tuple[str, ...]
    financial_benefits: dict[str, Any]
    income_ceiling_inr: Decimal | None
    income_ceiling_operator: str | None
    application_start: date | None
    application_deadline: date | None
    deadline_status: str
    official_scheme_url: str
    official_application_url: str | None
    verification_status: str
    last_verified_at: datetime
    primary_source: DiscoverySourceRow
    rule_groups: tuple[DiscoveryRuleGroupRow, ...]
    documents: tuple[DiscoveryDocumentRow, ...]
    official_sources: tuple[DiscoverySourceRow, ...]


@dataclass(frozen=True, slots=True)
class DiscoveryFilterOptionsRow:
    coverage_options: tuple[str, ...]
    education_levels: tuple[str, ...]
    categories: tuple[str, ...]
    verification_statuses: tuple[str, ...]
    deadline_statuses: tuple[str, ...]
    min_income_ceiling_inr: Decimal | None
    max_income_ceiling_inr: Decimal | None
    total_discoverable_schemes: int


def _try_parse_uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        return None


def _escape_like(term: str) -> str:
    """Escape SQL LIKE wildcard characters so user input is treated literally."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _income_ceiling_subquery():
    """Return subquery (scheme_id, income_ceiling_inr) from active numeric income rules."""
    numeric_cap = cast(cast(EligibilityRule.expected_value, Text), Numeric)
    return (
        select(
            EligibilityRule.scheme_id.label("scheme_id"),
            func.min(numeric_cap).label("income_ceiling_inr"),
        )
        .where(
            EligibilityRule.is_active.is_(True),
            EligibilityRule.profile_field == "annual_family_income",
            EligibilityRule.operator.in_(("lte", "lt")),
            func.jsonb_typeof(EligibilityRule.expected_value) == "number",
        )
        .group_by(EligibilityRule.scheme_id)
        .subquery("income_caps")
    )


def _status_clause(status_filter: DiscoverableStatus | None, include_stale: bool):
    if status_filter is not None:
        return ScholarshipScheme.verification_status == status_filter.value
    if include_stale:
        return ScholarshipScheme.verification_status.in_(("verified", "stale"))
    return ScholarshipScheme.verification_status == "verified"


class ScholarshipDiscoveryRepository:
    """Async read-only discovery queries over PostgreSQL scholarship catalogue tables."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_scholarships(
        self, filters: ScholarshipListFilters
    ) -> tuple[list[DiscoverySummaryRow], int]:
        income_caps = _income_ceiling_subquery()
        conditions = [_status_clause(filters.status, filters.include_stale)]

        if filters.query:
            escaped = f"%{_escape_like(filters.query.strip())}%"
            conditions.append(
                or_(
                    ScholarshipScheme.name.ilike(escaped, escape="\\"),
                    ScholarshipScheme.scheme_code.ilike(escaped, escape="\\"),
                    ScholarshipScheme.provider.ilike(escaped, escape="\\"),
                    ScholarshipScheme.summary.ilike(escaped, escape="\\"),
                )
            )
        if filters.education_level:
            conditions.append(
                ScholarshipScheme.education_levels.contains([filters.education_level])
            )
        if filters.coverage:
            conditions.append(ScholarshipScheme.coverage == filters.coverage)
        if filters.category:
            conditions.append(ScholarshipScheme.categories.contains([filters.category]))
        if filters.income_ceiling is not None:
            # Student-centric ceiling filter: return schemes whose verified cap >= given income.
            conditions.append(
                and_(
                    income_caps.c.income_ceiling_inr.is_not(None),
                    income_caps.c.income_ceiling_inr >= filters.income_ceiling,
                )
            )

        base_from = (
            select(
                ScholarshipScheme,
                ScholarshipSource.official_url.label("primary_source_url"),
                income_caps.c.income_ceiling_inr,
            )
            .join(ScholarshipSource, ScholarshipScheme.primary_source_id == ScholarshipSource.id)
            .outerjoin(income_caps, ScholarshipScheme.id == income_caps.c.scheme_id)
            .where(*conditions)
        )

        count_stmt = select(func.count()).select_from(base_from.subquery())
        total_items = int((await self._session.execute(count_stmt)).scalar_one())
        if total_items == 0:
            return [], 0

        order_map = {
            ScholarshipSortOption.NAME_ASC: (
                ScholarshipScheme.name.asc(),
                ScholarshipScheme.scheme_code.asc(),
            ),
            ScholarshipSortOption.NAME_DESC: (
                ScholarshipScheme.name.desc(),
                ScholarshipScheme.scheme_code.asc(),
            ),
            ScholarshipSortOption.DEADLINE_ASC: (
                ScholarshipScheme.application_deadline.asc().nulls_last(),
                ScholarshipScheme.name.asc(),
            ),
            ScholarshipSortOption.DEADLINE_DESC: (
                ScholarshipScheme.application_deadline.desc().nulls_last(),
                ScholarshipScheme.name.asc(),
            ),
            ScholarshipSortOption.VERIFIED_DESC: (
                ScholarshipScheme.last_verified_at.desc(),
                ScholarshipScheme.name.asc(),
            ),
            ScholarshipSortOption.INCOME_CEILING_ASC: (
                income_caps.c.income_ceiling_inr.asc().nulls_last(),
                ScholarshipScheme.name.asc(),
            ),
            ScholarshipSortOption.INCOME_CEILING_DESC: (
                income_caps.c.income_ceiling_inr.desc().nulls_last(),
                ScholarshipScheme.name.asc(),
            ),
        }

        offset = (filters.page - 1) * filters.page_size
        stmt = (
            base_from.order_by(*order_map[filters.sort])
            .offset(offset)
            .limit(filters.page_size)
        )
        rows = (await self._session.execute(stmt)).all()

        items = [
            DiscoverySummaryRow(
                scheme_code=scheme.scheme_code,
                name=scheme.name,
                summary=scheme.summary,
                provider=scheme.provider,
                coverage=scheme.coverage,
                categories=tuple(scheme.categories),
                education_levels=tuple(scheme.education_levels),
                financial_benefits=dict(scheme.financial_benefits),
                income_ceiling_inr=ceiling,
                application_deadline=scheme.application_deadline,
                deadline_status=scheme.deadline_status,
                official_scheme_url=scheme.official_scheme_url,
                official_application_url=scheme.official_application_url,
                primary_source_url=primary_source_url,
                verification_status=scheme.verification_status,
                last_verified_at=scheme.last_verified_at,
            )
            for scheme, primary_source_url, ceiling in rows
        ]
        return items, total_items

    async def get_scholarship_detail(self, identifier: str) -> DiscoveryDetailRow | None:
        cleaned = identifier.strip()
        if not cleaned:
            return None

        parsed_uuid = _try_parse_uuid(cleaned)
        id_clause = (
            ScholarshipScheme.id == parsed_uuid
            if parsed_uuid is not None
            else ScholarshipScheme.scheme_code == cleaned
        )
        scheme_stmt = (
            select(ScholarshipScheme, ScholarshipSource)
            .join(ScholarshipSource, ScholarshipScheme.primary_source_id == ScholarshipSource.id)
            .where(
                id_clause,
                # Exclude draft schemes from normal discovery detail endpoint.
                ScholarshipScheme.verification_status != "draft",
            )
        )
        result = (await self._session.execute(scheme_stmt)).one_or_none()
        if result is None:
            return None

        scheme, primary_src = result
        sources_by_url: dict[str, DiscoverySourceRow] = {
            primary_src.official_url: DiscoverySourceRow(
                portal_name=primary_src.portal_name,
                authority=primary_src.authority,
                official_url=primary_src.official_url,
                source_type=primary_src.source_type,
                last_verified_at=primary_src.last_verified_at,
            )
        }

        groups_stmt = (
            select(EligibilityRuleGroup)
            .where(EligibilityRuleGroup.scheme_id == scheme.id)
            .order_by(EligibilityRuleGroup.display_order.asc(), EligibilityRuleGroup.group_code.asc())
        )
        group_rows = list((await self._session.execute(groups_stmt)).scalars().all())

        rules_stmt = (
            select(EligibilityRule, ScholarshipSource)
            .join(ScholarshipSource, EligibilityRule.source_id == ScholarshipSource.id)
            .where(
                EligibilityRule.scheme_id == scheme.id,
                EligibilityRule.is_active.is_(True),
            )
            .order_by(EligibilityRule.rule_code.asc(), EligibilityRule.rule_version.asc())
        )
        rules_by_group: dict[uuid.UUID, list[DiscoveryRuleRow]] = {g.id: [] for g in group_rows}
        income_ceiling_inr: Decimal | None = None
        income_ceiling_operator: str | None = None

        for rule_row, src in (await self._session.execute(rules_stmt)).all():
            sources_by_url.setdefault(
                src.official_url,
                DiscoverySourceRow(
                    portal_name=src.portal_name,
                    authority=src.authority,
                    official_url=src.official_url,
                    source_type=src.source_type,
                    last_verified_at=src.last_verified_at,
                ),
            )
            if (
                rule_row.profile_field == "annual_family_income"
                and rule_row.operator in ("lte", "lt")
                and isinstance(rule_row.expected_value, (int, float))
                and not isinstance(rule_row.expected_value, bool)
            ):
                candidate = Decimal(str(rule_row.expected_value))
                if income_ceiling_inr is None or candidate < income_ceiling_inr:
                    income_ceiling_inr = candidate
                    income_ceiling_operator = rule_row.operator

            bucket = rules_by_group.get(rule_row.rule_group_id)
            if bucket is not None:
                bucket.append(
                    DiscoveryRuleRow(
                        rule_code=rule_row.rule_code,
                        profile_field=rule_row.profile_field,
                        operator=rule_row.operator,
                        expected_value=rule_row.expected_value,
                        is_mandatory=rule_row.is_mandatory,
                        description=rule_row.description,
                        exception_notes=rule_row.exception_notes,
                        source_reference=src.official_url,
                        last_verified_at=rule_row.last_verified_at,
                    )
                )

        # Include only groups that contain active rules in public discovery detail.
        rule_groups = tuple(
            DiscoveryRuleGroupRow(
                group_code=g.group_code,
                condition_type=g.condition_type,
                is_mandatory=g.is_mandatory,
                display_order=g.display_order,
                description=g.description,
                rules=tuple(rules_by_group[g.id]),
            )
            for g in group_rows
            if rules_by_group[g.id]
        )

        docs_stmt = (
            select(ScholarshipDocument, ScholarshipSource)
            .join(ScholarshipSource, ScholarshipDocument.source_id == ScholarshipSource.id)
            .where(ScholarshipDocument.scheme_id == scheme.id)
            .order_by(ScholarshipDocument.is_mandatory.desc(), ScholarshipDocument.document_name.asc())
        )
        documents: list[DiscoveryDocumentRow] = []
        for doc_row, src in (await self._session.execute(docs_stmt)).all():
            sources_by_url.setdefault(
                src.official_url,
                DiscoverySourceRow(
                    portal_name=src.portal_name,
                    authority=src.authority,
                    official_url=src.official_url,
                    source_type=src.source_type,
                    last_verified_at=src.last_verified_at,
                ),
            )
            documents.append(
                DiscoveryDocumentRow(
                    document_code=doc_row.document_code,
                    document_name=doc_row.document_name,
                    is_mandatory=doc_row.is_mandatory,
                    condition_note=doc_row.condition_note,
                    purpose=doc_row.purpose,
                    official_instruction_ref=doc_row.official_instruction_ref,
                    source_reference=src.official_url,
                    last_verified_at=doc_row.last_verified_at,
                )
            )

        ordered_sources = tuple(
            sorted(sources_by_url.values(), key=lambda s: s.official_url)
        )
        return DiscoveryDetailRow(
            scheme_code=scheme.scheme_code,
            name=scheme.name,
            summary=scheme.summary,
            provider=scheme.provider,
            coverage=scheme.coverage,
            categories=tuple(scheme.categories),
            education_levels=tuple(scheme.education_levels),
            financial_benefits=dict(scheme.financial_benefits),
            income_ceiling_inr=income_ceiling_inr,
            income_ceiling_operator=income_ceiling_operator,
            application_start=scheme.application_start,
            application_deadline=scheme.application_deadline,
            deadline_status=scheme.deadline_status,
            official_scheme_url=scheme.official_scheme_url,
            official_application_url=scheme.official_application_url,
            verification_status=scheme.verification_status,
            last_verified_at=scheme.last_verified_at,
            primary_source=sources_by_url[primary_src.official_url],
            rule_groups=rule_groups,
            documents=tuple(documents),
            official_sources=ordered_sources,
        )

    async def get_scholarship_documents(self, identifier: str) -> SchemeDocumentsRow | None:
        """Load non-draft scheme document requirements and provenance without eligibility rules."""
        cleaned = identifier.strip()
        if not cleaned:
            return None

        parsed_uuid = _try_parse_uuid(cleaned)
        id_clause = (
            ScholarshipScheme.id == parsed_uuid
            if parsed_uuid is not None
            else ScholarshipScheme.scheme_code == cleaned
        )
        scheme_stmt = (
            select(ScholarshipScheme, ScholarshipSource)
            .join(ScholarshipSource, ScholarshipScheme.primary_source_id == ScholarshipSource.id)
            .where(
                id_clause,
                ScholarshipScheme.verification_status != "draft",
            )
        )
        result = (await self._session.execute(scheme_stmt)).one_or_none()
        if result is None:
            return None

        scheme, primary_src = result
        sources_by_url: dict[str, DiscoverySourceRow] = {
            primary_src.official_url: DiscoverySourceRow(
                portal_name=primary_src.portal_name,
                authority=primary_src.authority,
                official_url=primary_src.official_url,
                source_type=primary_src.source_type,
                last_verified_at=primary_src.last_verified_at,
            )
        }

        docs_stmt = (
            select(ScholarshipDocument, ScholarshipSource)
            .join(ScholarshipSource, ScholarshipDocument.source_id == ScholarshipSource.id)
            .where(ScholarshipDocument.scheme_id == scheme.id)
            .order_by(
                ScholarshipDocument.is_mandatory.desc(),
                ScholarshipDocument.document_name.asc(),
                ScholarshipDocument.document_code.asc(),
            )
        )
        documents: list[DiscoveryDocumentRow] = []
        for doc_row, src in (await self._session.execute(docs_stmt)).all():
            sources_by_url.setdefault(
                src.official_url,
                DiscoverySourceRow(
                    portal_name=src.portal_name,
                    authority=src.authority,
                    official_url=src.official_url,
                    source_type=src.source_type,
                    last_verified_at=src.last_verified_at,
                ),
            )
            documents.append(
                DiscoveryDocumentRow(
                    document_code=doc_row.document_code,
                    document_name=doc_row.document_name,
                    is_mandatory=doc_row.is_mandatory,
                    condition_note=doc_row.condition_note,
                    purpose=doc_row.purpose,
                    official_instruction_ref=doc_row.official_instruction_ref,
                    source_reference=src.official_url,
                    last_verified_at=doc_row.last_verified_at,
                    localized_names=dict(doc_row.localized_names or {}),
                )
            )

        ordered_sources = tuple(
            sorted(sources_by_url.values(), key=lambda s: s.official_url)
        )
        return SchemeDocumentsRow(
            scheme_code=scheme.scheme_code,
            name=scheme.name,
            official_application_url=scheme.official_application_url,
            application_steps=list(scheme.application_steps or []),
            verification_status=scheme.verification_status,
            last_verified_at=scheme.last_verified_at,
            documents=tuple(documents),
            official_sources=ordered_sources,
        )

    async def get_filter_options(
        self, *, include_stale: bool = False
    ) -> DiscoveryFilterOptionsRow:
        status_cond = _status_clause(None, include_stale)

        base_stmt = select(
            ScholarshipScheme.coverage,
            ScholarshipScheme.education_levels,
            ScholarshipScheme.categories,
            ScholarshipScheme.verification_status,
            ScholarshipScheme.deadline_status,
        ).where(status_cond)
        rows = (await self._session.execute(base_stmt)).all()

        coverages: set[str] = set()
        edu_levels: set[str] = set()
        categories: set[str] = set()
        statuses: set[str] = set()
        deadlines: set[str] = set()
        for cov, levels, cats, v_status, d_status in rows:
            coverages.add(cov)
            edu_levels.update(levels)
            categories.update(cats)
            statuses.add(v_status)
            deadlines.add(d_status)

        income_caps = _income_ceiling_subquery()
        cap_range_stmt = (
            select(
                func.min(income_caps.c.income_ceiling_inr),
                func.max(income_caps.c.income_ceiling_inr),
            )
            .select_from(ScholarshipScheme)
            .join(income_caps, ScholarshipScheme.id == income_caps.c.scheme_id)
            .where(status_cond)
        )
        min_cap, max_cap = (await self._session.execute(cap_range_stmt)).one()

        return DiscoveryFilterOptionsRow(
            coverage_options=tuple(sorted(coverages)),
            education_levels=tuple(sorted(edu_levels)),
            categories=tuple(sorted(categories)),
            verification_statuses=tuple(sorted(statuses)),
            deadline_statuses=tuple(sorted(deadlines)),
            min_income_ceiling_inr=min_cap,
            max_income_ceiling_inr=max_cap,
            total_discoverable_schemes=len(rows),
        )
