"""Deterministic scholarship eligibility engine (independent of FastAPI and SQLAlchemy)."""

from app.services.eligibility.evaluator import (
    compare_numeric_interval,
    compare_numeric_scalar,
    evaluate_group,
    evaluate_rule,
    evaluate_scheme,
)
from app.services.eligibility.models import (
    CriterionOutcomeKind,
    CriterionResult,
    GroupEvaluationResult,
    RuleDefinition,
    RuleGroupDefinition,
    RuleValidationError,
    SchemeEvaluationResult,
)
from app.services.eligibility.parser import (
    extract_profile_value,
    get_income_band_interval,
    is_income_in_band,
    parse_condition_type,
    parse_operator,
    parse_rule,
    parse_rule_group,
    to_finite_decimal,
    validate_expected_value,
    validate_profile_field,
)

__all__ = [
    "CriterionOutcomeKind",
    "CriterionResult",
    "GroupEvaluationResult",
    "RuleDefinition",
    "RuleGroupDefinition",
    "RuleValidationError",
    "SchemeEvaluationResult",
    "compare_numeric_interval",
    "compare_numeric_scalar",
    "evaluate_group",
    "evaluate_rule",
    "evaluate_scheme",
    "extract_profile_value",
    "get_income_band_interval",
    "is_income_in_band",
    "parse_condition_type",
    "parse_operator",
    "parse_rule",
    "parse_rule_group",
    "to_finite_decimal",
    "validate_expected_value",
    "validate_profile_field",
]
