"""Application service for Scholarship Discovery (Phase C3)."""

import math
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.core.exceptions import AppError
from app.repositories.scholarship_repository import (
    DiscoveryDetailRow,
    DiscoverySourceRow,
    DiscoverySummaryRow,
    ScholarshipDiscoveryRepository,
    ScholarshipListFilters,
    ScholarshipSortOption,
)
from app.schemas.scholarships import (
    DiscoveryRuleGroupSchema,
    DiscoveryRuleSchema,
    IncomeCeilingRangeSchema,
    OfficialSourceSchema,
    RequiredDocumentSchema,
    ScholarshipDetailResponse,
    ScholarshipFiltersResponse,
    ScholarshipListResponse,
    ScholarshipSummaryResponse,
)
from shared.common.constants import STALENESS_THRESHOLD_DAYS
from shared.schemas.common import PaginationMeta

_GUIDANCE_DISCLAIMER = (
    "Information is compiled from cited official sources for guidance only. "
    "Always verify current rules and deadlines on the official portal."
)


def _decimal_to_number(value: Decimal | None) -> int | float | None:
    if value is None:
        return None
    if value == value.to_integral_value():
        return int(value)
    return float(value)


def _compute_staleness(
    verification_status: str, last_verified_at: datetime, now: datetime
) -> tuple[bool, str | None]:
    threshold = now - timedelta(days=STALENESS_THRESHOLD_DAYS)
    if verification_status == "stale" or last_verified_at < threshold:
        return (
            True,
            (
                f"Last verified more than {STALENESS_THRESHOLD_DAYS} days ago; "
                "confirm latest details on the official portal."
            ),
        )
    return False, None


def _to_source_schema(row: DiscoverySourceRow) -> OfficialSourceSchema:
    return OfficialSourceSchema(
        portal_name=row.portal_name,
        authority=row.authority,
        official_url=row.official_url,
        source_type=row.source_type,
        last_verified_at=row.last_verified_at,
    )


def _to_summary(row: DiscoverySummaryRow, now: datetime) -> ScholarshipSummaryResponse:
    is_stale, staleness_warning = _compute_staleness(
        row.verification_status, row.last_verified_at, now
    )
    return ScholarshipSummaryResponse(
        scholarship_id=row.scheme_code,
        scheme_code=row.scheme_code,
        name=row.name,
        summary=row.summary,
        provider=row.provider,
        coverage=row.coverage,
        categories=list(row.categories),
        education_levels=list(row.education_levels),
        financial_benefits=row.financial_benefits,
        income_ceiling_inr=_decimal_to_number(row.income_ceiling_inr),
        application_deadline=row.application_deadline,
        deadline_status=row.deadline_status,
        official_scheme_url=row.official_scheme_url,
        official_application_url=row.official_application_url,
        source_reference=row.primary_source_url,
        verification_status=row.verification_status,
        is_stale=is_stale,
        staleness_warning=staleness_warning,
        last_verified_at=row.last_verified_at,
        eligibility_evaluation_endpoint=(
            f"/api/v1/scholarships/{row.scheme_code}/eligibility/evaluate"
        ),
    )


def _to_detail(row: DiscoveryDetailRow, now: datetime) -> ScholarshipDetailResponse:
    is_stale, staleness_warning = _compute_staleness(
        row.verification_status, row.last_verified_at, now
    )
    return ScholarshipDetailResponse(
        scholarship_id=row.scheme_code,
        scheme_code=row.scheme_code,
        name=row.name,
        description=row.summary,
        provider=row.provider,
        coverage=row.coverage,
        categories=list(row.categories),
        education_levels=list(row.education_levels),
        financial_benefits=row.financial_benefits,
        income_ceiling_inr=_decimal_to_number(row.income_ceiling_inr),
        income_ceiling_operator=row.income_ceiling_operator,
        application_start=row.application_start,
        application_deadline=row.application_deadline,
        deadline_status=row.deadline_status,
        official_scheme_url=row.official_scheme_url,
        official_application_url=row.official_application_url,
        primary_source=_to_source_schema(row.primary_source),
        official_sources=[_to_source_schema(s) for s in row.official_sources],
        eligibility_criteria=[
            DiscoveryRuleGroupSchema(
                group_code=g.group_code,
                condition_type=g.condition_type,
                is_mandatory=g.is_mandatory,
                display_order=g.display_order,
                description=g.description,
                rules=[
                    DiscoveryRuleSchema(
                        rule_code=r.rule_code,
                        profile_field=r.profile_field,
                        operator=r.operator,
                        expected_value=r.expected_value,
                        is_mandatory=r.is_mandatory,
                        description=r.description,
                        exception_notes=r.exception_notes,
                        source_reference=r.source_reference,
                        last_verified_at=r.last_verified_at,
                    )
                    for r in g.rules
                ],
            )
            for g in row.rule_groups
        ],
        required_documents=[
            RequiredDocumentSchema(
                document_code=d.document_code,
                document_name=d.document_name,
                is_mandatory=d.is_mandatory,
                condition_note=d.condition_note,
                purpose=d.purpose,
                official_instruction_ref=d.official_instruction_ref,
                source_reference=d.source_reference,
                last_verified_at=d.last_verified_at,
            )
            for d in row.documents
        ],
        verification_status=row.verification_status,
        is_stale=is_stale,
        staleness_warning=staleness_warning,
        last_verified_at=row.last_verified_at,
        eligibility_evaluation_endpoint=(
            f"/api/v1/scholarships/{row.scheme_code}/eligibility/evaluate"
        ),
        disclaimer=_GUIDANCE_DISCLAIMER,
    )


class ScholarshipDiscoveryService:
    """Coordinates read-only scholarship discovery without duplicating C1 eligibility logic."""

    def __init__(self, repository: ScholarshipDiscoveryRepository) -> None:
        self._repository = repository

    async def list_scholarships(
        self, filters: ScholarshipListFilters
    ) -> ScholarshipListResponse:
        rows, total_items = await self._repository.list_scholarships(filters)
        now = datetime.now(UTC)
        total_pages = math.ceil(total_items / filters.page_size) if total_items else 0
        return ScholarshipListResponse(
            items=[_to_summary(row, now) for row in rows],
            pagination=PaginationMeta(
                page=filters.page,
                page_size=filters.page_size,
                total_items=total_items,
                total_pages=total_pages,
            ),
        )

    async def get_scholarship_detail(
        self, scholarship_id: str
    ) -> ScholarshipDetailResponse:
        row = await self._repository.get_scholarship_detail(scholarship_id)
        if row is None:
            raise AppError(
                code="SCHOLARSHIP_NOT_FOUND",
                message="Scholarship not found.",
                status_code=404,
                retryable=False,
            )
        return _to_detail(row, datetime.now(UTC))

    async def get_filter_options(
        self, *, include_stale: bool = False
    ) -> ScholarshipFiltersResponse:
        opts = await self._repository.get_filter_options(include_stale=include_stale)
        return ScholarshipFiltersResponse(
            coverage_options=list(opts.coverage_options),
            education_levels=list(opts.education_levels),
            categories=list(opts.categories),
            verification_statuses=list(opts.verification_statuses),
            deadline_statuses=list(opts.deadline_statuses),
            income_ceiling_range=IncomeCeilingRangeSchema(
                min_inr=_decimal_to_number(opts.min_income_ceiling_inr),
                max_inr=_decimal_to_number(opts.max_income_ceiling_inr),
            ),
            sort_options=list(ScholarshipSortOption),
            total_discoverable_schemes=opts.total_discoverable_schemes,
        )
