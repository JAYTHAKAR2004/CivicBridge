"""Strict Pydantic v2 schemas for deterministic eligibility evaluation."""

import math
import re
from datetime import datetime
from typing import Any

from pydantic import Field, field_validator
from shared.common.constants import DISALLOWED_PII_FIELDS
from shared.common.enums import EducationLevel, EligibilityStatus, IncomeBand, InstitutionType
from shared.schemas.common import StrictBaseModel

_EXTRA_KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_DISALLOWED_EXTRA_KEY_SUBSTRINGS: tuple[str, ...] = (
    "aadhaar",
    "aadhar",
    "pan_number",
    "bank_account",
    "bank_acct",
    "ifsc",
    "upi",
    "password",
    "passwd",
    "otp",
    "cvv",
    "secret",
    "api_key",
    "token",
    "credit_card",
    "debit_card",
    "phone",
    "mobile",
    "email",
    "ration_card",
    "dob",
    "date_of_birth",
    "address",
)
_MAX_EXTRA_ATTRIBUTES = 20
_MAX_EXTRA_LIST_ITEMS = 20
_MAX_STRING_LEN = 128

ExtraAttrValue = str | int | float | bool | list[str]


class StudentEligibilityProfile(StrictBaseModel):
    """Non-PII student profile fields permitted for deterministic eligibility evaluation.

    Uses extra='forbid' so disallowed identifiers (e.g., Aadhaar, PAN, bank account)
    and unrecognized fields are rejected safely with HTTP 422.
    """

    study_state: str | None = Field(default=None, min_length=1, max_length=_MAX_STRING_LEN)
    study_district: str | None = Field(default=None, min_length=1, max_length=_MAX_STRING_LEN)
    education_level: EducationLevel | None = None
    course_name: str | None = Field(default=None, min_length=1, max_length=_MAX_STRING_LEN)
    institution_type: InstitutionType | None = None
    academic_percentage: float | None = Field(default=None, ge=0.0, le=100.0)
    current_year_of_study: int | None = Field(default=None, ge=1, le=6)
    domicile_state: str | None = Field(default=None, min_length=1, max_length=_MAX_STRING_LEN)
    annual_family_income: float | None = Field(default=None, ge=0.0)
    income_band: IncomeBand | None = None
    reservation_category: str | None = Field(default=None, min_length=1, max_length=64)
    gender: str | None = Field(default=None, min_length=1, max_length=64)
    has_disability: bool | None = None
    is_minority: bool | None = None
    extra_scheme_attributes: dict[str, ExtraAttrValue] | None = None

    @field_validator("annual_family_income", "academic_percentage", mode="before")
    @classmethod
    def _reject_bool_and_non_finite_float(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool):
            raise ValueError("Boolean values are not allowed for numeric fields.")  # noqa: TRY004
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("Numeric value must be finite.")
        return value

    @field_validator("current_year_of_study", mode="before")
    @classmethod
    def _reject_bool_for_year(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, (bool, float)):
            raise ValueError("Year of study must be an integer between 1 and 6.")  # noqa: TRY004
        return value

    @field_validator(
        "study_state",
        "study_district",
        "course_name",
        "domicile_state",
        "reservation_category",
        "gender",
        mode="before",
    )
    @classmethod
    def _strip_strings(cls, value: Any) -> Any:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Field must be a string.")  # noqa: TRY004
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be blank whitespace.")
        return stripped

    @field_validator("extra_scheme_attributes")
    @classmethod
    def _validate_extra_attributes(
        cls, value: dict[str, ExtraAttrValue] | None
    ) -> dict[str, ExtraAttrValue] | None:
        if value is None:
            return None
        if len(value) > _MAX_EXTRA_ATTRIBUTES:
            raise ValueError(
                f"extra_scheme_attributes supports at most {_MAX_EXTRA_ATTRIBUTES} keys."
            )
        for key, item in value.items():
            if key in DISALLOWED_PII_FIELDS or any(
                sub in key.casefold() for sub in _DISALLOWED_EXTRA_KEY_SUBSTRINGS
            ):
                raise ValueError(f"Disallowed PII attribute '{key}' is not accepted.")
            if not _EXTRA_KEY_PATTERN.fullmatch(key):
                raise ValueError(f"Invalid attribute key '{key}'.")
            if isinstance(item, float) and not math.isfinite(item):
                raise ValueError(f"Attribute '{key}' must be finite.")
            if isinstance(item, str) and len(item) > _MAX_STRING_LEN:
                raise ValueError(f"Attribute '{key}' exceeds maximum length.")
            if isinstance(item, list):
                if len(item) > _MAX_EXTRA_LIST_ITEMS:
                    raise ValueError(f"Attribute '{key}' exceeds {_MAX_EXTRA_LIST_ITEMS} items.")
                for entry in item:
                    if len(entry) > _MAX_STRING_LEN:
                        raise ValueError(f"List entry in '{key}' exceeds maximum length.")
        return value


class EligibilityEvaluateRequest(StrictBaseModel):
    """Request body for evaluating a student profile against one scholarship scheme."""

    student_profile: StudentEligibilityProfile


class CriterionOutcomeSchema(StrictBaseModel):
    """Explainable outcome for a single deterministic eligibility rule."""

    rule_code: str
    group_code: str
    profile_field: str
    operator: str
    outcome: str
    is_mandatory: bool
    description: str
    reason: str
    source_reference: str
    expected_value: Any = None
    provided_value_present: bool
    exception_notes: str | None = None
    last_verified_at: datetime | None = None


class EligibilityEvaluateResponse(StrictBaseModel):
    """Structured deterministic eligibility evaluation response (guidance only)."""

    scholarship_id: str
    eligibility_status: EligibilityStatus
    status_label: str
    evaluated_at: datetime
    satisfied_criteria: list[CriterionOutcomeSchema]
    unmet_criteria: list[CriterionOutcomeSchema]
    missing_information: list[CriterionOutcomeSchema]
    warnings: list[str]
    explanation: str
    profile_fields_used: list[str]
    disclaimer: str
