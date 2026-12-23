"""Typed immutable domain models for deterministic eligibility evaluation."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from shared.common.enums import ConditionType, EligibilityStatus, RuleOperator

CriterionOutcomeKind = Literal["satisfied", "unmet", "missing_information"]


class RuleValidationError(ValueError):
    """Raised when a curated eligibility rule or rule group is malformed or unsupported."""


@dataclass(frozen=True, slots=True)
class RuleDefinition:
    rule_code: str
    group_code: str
    profile_field: str
    operator: RuleOperator
    expected_value: Any
    is_mandatory: bool
    description: str
    source_reference: str
    exception_notes: str | None = None
    last_verified_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class RuleGroupDefinition:
    group_code: str
    condition_type: ConditionType
    is_mandatory: bool
    display_order: int
    description: str | None = None
    rules: tuple[RuleDefinition, ...] = ()


@dataclass(frozen=True, slots=True)
class CriterionResult:
    rule_code: str
    group_code: str
    profile_field: str
    operator: str
    outcome: CriterionOutcomeKind
    is_mandatory: bool
    description: str
    reason: str
    source_reference: str
    expected_value: Any = None
    provided_value_present: bool = False
    exception_notes: str | None = None
    last_verified_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class GroupEvaluationResult:
    group_code: str
    condition_type: str
    is_mandatory: bool
    outcome: CriterionOutcomeKind
    criteria: tuple[CriterionResult, ...] = ()


@dataclass(frozen=True, slots=True)
class SchemeEvaluationResult:
    scholarship_id: str
    eligibility_status: EligibilityStatus
    status_label: str
    evaluated_at: datetime
    satisfied_criteria: tuple[CriterionResult, ...] = ()
    unmet_criteria: tuple[CriterionResult, ...] = ()
    missing_information: tuple[CriterionResult, ...] = ()
    warnings: tuple[str, ...] = ()
    explanation: str = ""
    profile_fields_used: tuple[str, ...] = ()
    groups: tuple[GroupEvaluationResult, ...] = field(default_factory=tuple)
    disclaimer: str = (
        "Guidance only based on recorded criteria — not official government approval."
    )
