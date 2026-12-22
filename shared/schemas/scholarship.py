"""Canonical scholarship, document, step, and eligibility DTO contracts."""

from datetime import date, datetime
from typing import Any

from pydantic import Field, field_validator

from shared.common.constants import ALLOWED_LOCALES
from shared.common.enums import (
    Coverage,
    DeadlineStatus,
    EligibilityStatus,
    ScholarshipCategory,
    VerificationStatus,
)
from shared.schemas.common import StrictBaseModel


def _ensure_https_url(value: str | None) -> str | None:
    if value is not None and not value.startswith("https://"):
        raise ValueError("URL must use https://")
    return value


class ApplicationStep(StrictBaseModel):
    step_no: int = Field(ge=1)
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    localized: dict[str, dict[str, str]] = Field(default_factory=dict)
    official_ref: str | None = None

    @field_validator("localized")
    @classmethod
    def validate_locales(cls, value: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
        invalid = set(value.keys()) - set(ALLOWED_LOCALES)
        if invalid:
            raise ValueError(f"Unsupported locale keys: {sorted(invalid)}")
        return value

    @field_validator("official_ref")
    @classmethod
    def validate_ref(cls, value: str | None) -> str | None:
        return _ensure_https_url(value)


class SchemeSummary(StrictBaseModel):
    scheme_code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    provider: str = Field(min_length=1)
    coverage: Coverage
    categories: list[ScholarshipCategory] = Field(min_length=1)
    financial_benefits: dict[str, Any]
    application_deadline: date | None = None
    deadline_status: DeadlineStatus
    official_scheme_url: str
    official_application_url: str | None = None
    source_reference: str
    verification_status: VerificationStatus
    is_stale: bool = False
    staleness_warning: str | None = None
    last_verified_at: datetime
    retrieval_score: float | None = None
    retrieval_mode: str | None = None
    translation_fallback: bool = False

    @field_validator("official_scheme_url", "source_reference")
    @classmethod
    def validate_required_https(cls, value: str) -> str:
        checked = _ensure_https_url(value)
        assert checked is not None
        return checked

    @field_validator("official_application_url")
    @classmethod
    def validate_optional_https(cls, value: str | None) -> str | None:
        return _ensure_https_url(value)


class DocumentItem(StrictBaseModel):
    document_code: str = Field(min_length=1)
    document_name: str = Field(min_length=1)
    is_mandatory: bool = True
    condition_note: str | None = None
    purpose: str | None = None
    official_instruction_ref: str | None = None
    source_reference: str
    last_verified_at: datetime

    @field_validator("source_reference")
    @classmethod
    def validate_source_https(cls, value: str) -> str:
        checked = _ensure_https_url(value)
        assert checked is not None
        return checked

    @field_validator("official_instruction_ref")
    @classmethod
    def validate_instruction_https(cls, value: str | None) -> str | None:
        return _ensure_https_url(value)


class ConditionOutcome(StrictBaseModel):
    rule_code: str
    group_code: str
    profile_field: str | None = None
    description: str
    provided_value: Any = None
    reason_requested: str | None = None
    exception_notes: str | None = None
    source_reference: str
    last_verified_at: datetime | None = None

    @field_validator("source_reference")
    @classmethod
    def validate_source_https(cls, value: str) -> str:
        checked = _ensure_https_url(value)
        assert checked is not None
        return checked


class EligibilityResult(StrictBaseModel):
    scheme_code: str
    eligibility_status: EligibilityStatus
    status_label: str
    verification_status: VerificationStatus
    is_stale: bool = False
    income_evaluation_note: str | None = None
    satisfied_conditions: list[ConditionOutcome] = Field(default_factory=list)
    unmet_conditions: list[ConditionOutcome] = Field(default_factory=list)
    missing_conditions: list[ConditionOutcome] = Field(default_factory=list)
    disclaimer: str = (
        "Guidance only based on recorded criteria — not official scholarship approval."
    )
