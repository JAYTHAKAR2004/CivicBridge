"""Strict Pydantic v2 response schemas for Scholarship Discovery (Phase C3)."""

from datetime import date, datetime
from typing import Any

from app.repositories.scholarship_repository import ScholarshipSortOption
from shared.schemas.common import PaginatedResponse, StrictBaseModel


class OfficialSourceSchema(StrictBaseModel):
    """Official government source provenance metadata."""

    portal_name: str
    authority: str
    official_url: str
    source_type: str
    last_verified_at: datetime


class DiscoveryRuleSchema(StrictBaseModel):
    """Public representation of an active deterministic eligibility rule."""

    rule_code: str
    profile_field: str
    operator: str
    expected_value: Any
    is_mandatory: bool
    description: str
    exception_notes: str | None = None
    source_reference: str
    last_verified_at: datetime


class DiscoveryRuleGroupSchema(StrictBaseModel):
    """Public representation of an active single-combinator eligibility rule group."""

    group_code: str
    condition_type: str
    is_mandatory: bool
    display_order: int
    description: str | None = None
    rules: list[DiscoveryRuleSchema]


class RequiredDocumentSchema(StrictBaseModel):
    """Public representation of a verified required/conditional document."""

    document_code: str
    document_name: str
    is_mandatory: bool
    condition_note: str | None = None
    purpose: str | None = None
    official_instruction_ref: str | None = None
    source_reference: str
    last_verified_at: datetime


class ScholarshipSummaryResponse(StrictBaseModel):
    """Compact verified scholarship card for paginated discovery listings."""

    scholarship_id: str
    scheme_code: str
    name: str
    summary: str
    provider: str
    coverage: str
    categories: list[str]
    education_levels: list[str]
    financial_benefits: dict[str, Any]
    income_ceiling_inr: int | float | None = None
    application_deadline: date | None = None
    deadline_status: str
    official_scheme_url: str
    official_application_url: str | None = None
    source_reference: str
    verification_status: str
    is_stale: bool
    staleness_warning: str | None = None
    last_verified_at: datetime
    eligibility_evaluation_endpoint: str


class ScholarshipListResponse(PaginatedResponse[ScholarshipSummaryResponse]):
    """Paginated discovery list response."""


class ScholarshipDetailResponse(StrictBaseModel):
    """Full verified scholarship detail with criteria, documents, and provenance."""

    scholarship_id: str
    scheme_code: str
    name: str
    description: str
    provider: str
    coverage: str
    categories: list[str]
    education_levels: list[str]
    financial_benefits: dict[str, Any]
    income_ceiling_inr: int | float | None = None
    income_ceiling_operator: str | None = None
    application_start: date | None = None
    application_deadline: date | None = None
    deadline_status: str
    official_scheme_url: str
    official_application_url: str | None = None
    primary_source: OfficialSourceSchema
    official_sources: list[OfficialSourceSchema]
    eligibility_criteria: list[DiscoveryRuleGroupSchema]
    required_documents: list[RequiredDocumentSchema]
    verification_status: str
    is_stale: bool
    staleness_warning: str | None = None
    last_verified_at: datetime
    eligibility_evaluation_endpoint: str
    disclaimer: str


class IncomeCeilingRangeSchema(StrictBaseModel):
    min_inr: int | float | None = None
    max_inr: int | float | None = None


class ScholarshipFiltersResponse(StrictBaseModel):
    """Database-derived filter values available for normal scholarship discovery."""

    coverage_options: list[str]
    education_levels: list[str]
    categories: list[str]
    verification_statuses: list[str]
    deadline_statuses: list[str]
    income_ceiling_range: IncomeCeilingRangeSchema
    sort_options: list[ScholarshipSortOption]
    total_discoverable_schemes: int
