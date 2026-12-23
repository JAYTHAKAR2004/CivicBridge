"""Strict validation and parsing for eligibility rules, groups, and numeric intervals."""

import math
import re
from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.services.eligibility.models import (
    RuleDefinition,
    RuleGroupDefinition,
    RuleValidationError,
)
from shared.common.constants import (
    ALLOWED_PROFILE_FIELDS,
    DISALLOWED_PII_FIELDS,
    INCOME_BAND_INTERVALS,
)
from shared.common.enums import ConditionType, IncomeBand, RuleOperator

_EXTRA_ATTR_PATTERN = re.compile(r"^extra_scheme_attributes\.([a-z][a-z0-9_]{0,63})$")
_NUMERIC_OPERATORS: frozenset[RuleOperator] = frozenset(
    {RuleOperator.LT, RuleOperator.LTE, RuleOperator.GT, RuleOperator.GTE}
)
_LIST_OPERATORS: frozenset[RuleOperator] = frozenset(
    {RuleOperator.IN, RuleOperator.NOT_IN, RuleOperator.CONTAINS_ANY}
)


def to_finite_decimal(value: Any) -> Decimal | None:
    """Convert an int/float/Decimal (never bool) to a finite Decimal, else None."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return Decimal(str(value))
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            parsed = Decimal(stripped)
            return parsed if parsed.is_finite() else None
        except InvalidOperation:
            return None
    return None


def validate_profile_field(profile_field: str) -> str:
    """Ensure a rule references only approved non-PII profile fields."""
    if not isinstance(profile_field, str) or not profile_field.strip():
        raise RuleValidationError("Rule profile_field must be a non-empty string.")
    field = profile_field.strip()
    if field in DISALLOWED_PII_FIELDS:
        raise RuleValidationError(f"Rule references disallowed PII field '{field}'.")
    if field in ALLOWED_PROFILE_FIELDS:
        return field
    match = _EXTRA_ATTR_PATTERN.fullmatch(field)
    if match and match.group(1) not in DISALLOWED_PII_FIELDS:
        return field
    raise RuleValidationError(f"Unsupported rule profile_field '{field}'.")


def parse_operator(raw_operator: str | RuleOperator) -> RuleOperator:
    if isinstance(raw_operator, RuleOperator):
        return raw_operator
    if not isinstance(raw_operator, str):
        raise RuleValidationError("Rule operator must be a string.")
    try:
        return RuleOperator(raw_operator)
    except ValueError as exc:
        raise RuleValidationError(f"Unsupported rule operator '{raw_operator}'.") from exc


def parse_condition_type(raw_condition_type: str | ConditionType) -> ConditionType:
    if isinstance(raw_condition_type, ConditionType):
        return raw_condition_type
    if not isinstance(raw_condition_type, str):
        raise RuleValidationError("Group condition_type must be a string.")
    try:
        return ConditionType(raw_condition_type)
    except ValueError as exc:
        raise RuleValidationError(
            f"Unsupported group condition_type '{raw_condition_type}'."
        ) from exc


def validate_expected_value(operator: RuleOperator, expected_value: Any) -> Any:
    """Validate that expected_value matches the exact contract required by operator."""
    if expected_value is None:
        raise RuleValidationError(f"Operator '{operator.value}' requires a non-null expected_value.")

    if operator in _NUMERIC_OPERATORS:
        numeric = to_finite_decimal(expected_value)
        if numeric is None:
            raise RuleValidationError(
                f"Operator '{operator.value}' requires a finite numeric expected_value."
            )
        return numeric

    if operator is RuleOperator.BETWEEN:
        if not isinstance(expected_value, (list, tuple)) or len(expected_value) != 2:
            raise RuleValidationError(
                "Operator 'between' requires a 2-element [min, max] expected_value."
            )
        low = to_finite_decimal(expected_value[0])
        high = to_finite_decimal(expected_value[1])
        if low is None or high is None or low > high:
            raise RuleValidationError(
                "Operator 'between' requires finite numeric bounds with min <= max."
            )
        return (low, high)

    if operator in _LIST_OPERATORS:
        if not isinstance(expected_value, (list, tuple)) or len(expected_value) == 0:
            raise RuleValidationError(
                f"Operator '{operator.value}' requires a non-empty list expected_value."
            )
        return tuple(expected_value)

    if operator is RuleOperator.BOOLEAN_IS:
        if not isinstance(expected_value, bool):
            raise RuleValidationError("Operator 'boolean_is' requires a boolean expected_value.")
        return expected_value

    return expected_value


def parse_rule(
    *,
    rule_code: str,
    group_code: str,
    profile_field: str,
    operator: str | RuleOperator,
    expected_value: Any,
    is_mandatory: bool,
    description: str,
    source_reference: str,
    exception_notes: str | None = None,
    last_verified_at: datetime | None = None,
) -> RuleDefinition:
    if not rule_code or not rule_code.strip():
        raise RuleValidationError("rule_code must be non-empty.")
    if not group_code or not group_code.strip():
        raise RuleValidationError("group_code must be non-empty.")
    if not source_reference or not source_reference.startswith("https://"):
        raise RuleValidationError(
            f"Rule '{rule_code}' must have a valid https:// source_reference."
        )
    parsed_op = parse_operator(operator)
    validated_field = validate_profile_field(profile_field)
    validated_expected = validate_expected_value(parsed_op, expected_value)
    return RuleDefinition(
        rule_code=rule_code.strip(),
        group_code=group_code.strip(),
        profile_field=validated_field,
        operator=parsed_op,
        expected_value=validated_expected,
        is_mandatory=bool(is_mandatory),
        description=description.strip() if description else rule_code.strip(),
        source_reference=source_reference,
        exception_notes=exception_notes,
        last_verified_at=last_verified_at,
    )


def parse_rule_group(
    *,
    group_code: str,
    condition_type: str | ConditionType,
    is_mandatory: bool,
    display_order: int,
    description: str | None = None,
    rules: list[RuleDefinition] | tuple[RuleDefinition, ...] = (),
) -> RuleGroupDefinition:
    if not group_code or not group_code.strip():
        raise RuleValidationError("group_code must be non-empty.")
    return RuleGroupDefinition(
        group_code=group_code.strip(),
        condition_type=parse_condition_type(condition_type),
        is_mandatory=bool(is_mandatory),
        display_order=int(display_order),
        description=description,
        rules=tuple(rules),
    )


def get_income_band_interval(raw_band: Any) -> tuple[Decimal, Decimal | None] | None:
    """Resolve a canonical provisional income_band into a half-open [L, U) Decimal interval."""
    if raw_band is None:
        return None
    try:
        band = raw_band if isinstance(raw_band, IncomeBand) else IncomeBand(str(raw_band).strip())
    except ValueError:
        return None
    low, high = INCOME_BAND_INTERVALS[band]
    return Decimal(low), (Decimal(high) if high is not None else None)


def is_income_in_band(exact_income: Decimal, band_interval: tuple[Decimal, Decimal | None]) -> bool:
    """Check membership under half-open [L, U) semantics."""
    low, high = band_interval
    if exact_income < low:
        return False
    return high is None or exact_income < high


def extract_profile_value(profile: Mapping[str, Any], profile_field: str) -> Any:
    """Read a validated profile_field (supports nested extra_scheme_attributes.<key>)."""
    if profile_field.startswith("extra_scheme_attributes."):
        nested_key = profile_field.split(".", 1)[1]
        extras = profile.get("extra_scheme_attributes")
        if isinstance(extras, Mapping):
            return extras.get(nested_key)
        return None
    return profile.get(profile_field)
