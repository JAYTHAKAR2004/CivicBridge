"""Pure deterministic scholarship eligibility rule engine (ACP v1.0).

No LLM, database, or FastAPI dependencies. Identical inputs always yield
identical outcomes.
"""

from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.services.eligibility.models import (
    CriterionOutcomeKind,
    CriterionResult,
    GroupEvaluationResult,
    RuleDefinition,
    RuleGroupDefinition,
    SchemeEvaluationResult,
)
from app.services.eligibility.parser import (
    extract_profile_value,
    get_income_band_interval,
    is_income_in_band,
    to_finite_decimal,
)
from shared.common.constants import ELIGIBILITY_STATUS_LABELS
from shared.common.enums import ConditionType, EligibilityStatus, RuleOperator


def _normalize_scalar(value: Any) -> Any:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().casefold()
    num = to_finite_decimal(value)
    if num is not None:
        return num
    return value


def _scalars_equal(left: Any, right: Any) -> bool:
    norm_left = _normalize_scalar(left)
    norm_right = _normalize_scalar(right)
    if isinstance(norm_left, bool) != isinstance(norm_right, bool):
        return False
    return bool(norm_left == norm_right)


def _serialize_expected(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value) if value % 1 else int(value)
    if isinstance(value, tuple):
        return [_serialize_expected(v) for v in value]
    return value


def compare_numeric_scalar(
    actual: Decimal,
    operator: RuleOperator,
    expected: Decimal | tuple[Decimal, Decimal],
) -> bool:
    """Exact comparison when a single numeric student value is known."""
    if operator is RuleOperator.LT:
        assert isinstance(expected, Decimal)
        return actual < expected
    if operator is RuleOperator.LTE:
        assert isinstance(expected, Decimal)
        return actual <= expected
    if operator is RuleOperator.GT:
        assert isinstance(expected, Decimal)
        return actual > expected
    if operator is RuleOperator.GTE:
        assert isinstance(expected, Decimal)
        return actual >= expected
    if operator is RuleOperator.BETWEEN:
        assert isinstance(expected, tuple)
        return expected[0] <= actual <= expected[1]
    raise ValueError(f"Non-numeric operator passed to compare_numeric_scalar: {operator}")


def compare_numeric_interval(
    low: Decimal,
    high: Decimal | None,
    operator: RuleOperator,
    expected: Decimal | tuple[Decimal, Decimal],
) -> CriterionOutcomeKind:
    """Deterministic comparison for a half-open student income interval [L, U).

    `high is None` represents +infinity.
    Every x in [L, U) satisfies L <= x < U (upper bound U is excluded).
    """
    if operator is RuleOperator.LTE:
        assert isinstance(expected, Decimal)
        if high is not None and high <= expected:
            return "satisfied"
        if low > expected:
            return "unmet"
        return "missing_information"

    if operator is RuleOperator.LT:
        assert isinstance(expected, Decimal)
        if high is not None and high <= expected:
            return "satisfied"
        if low >= expected:
            return "unmet"
        return "missing_information"

    if operator is RuleOperator.GTE:
        assert isinstance(expected, Decimal)
        if low >= expected:
            return "satisfied"
        if high is not None and high <= expected:
            return "unmet"
        return "missing_information"

    if operator is RuleOperator.GT:
        assert isinstance(expected, Decimal)
        if low > expected:
            return "satisfied"
        if high is not None and high <= expected:
            return "unmet"
        return "missing_information"

    if operator is RuleOperator.BETWEEN:
        assert isinstance(expected, tuple)
        bound_a, bound_b = expected
        if low >= bound_a and high is not None and high <= bound_b:
            return "satisfied"
        if (high is not None and high <= bound_a) or low > bound_b:
            return "unmet"
        return "missing_information"

    raise ValueError(f"Unsupported interval operator: {operator}")


def _evaluate_income_rule(
    rule: RuleDefinition,
    profile: Mapping[str, Any],
    warnings: list[str],
    fields_used: set[str],
) -> CriterionResult:
    exact_raw = profile.get("annual_family_income")
    band_raw = profile.get("income_band")

    exact_val = to_finite_decimal(exact_raw)
    band_interval = get_income_band_interval(band_raw)

    # Reject contradictory negative exact income safely as missing/unusable.
    if exact_raw is not None and (exact_val is None or exact_val < 0):
        return CriterionResult(
            rule_code=rule.rule_code,
            group_code=rule.group_code,
            profile_field=rule.profile_field,
            operator=rule.operator.value,
            outcome="missing_information",
            is_mandatory=rule.is_mandatory,
            description=rule.description,
            reason="Provided annual_family_income is invalid or negative.",
            source_reference=rule.source_reference,
            expected_value=_serialize_expected(rule.expected_value),
            provided_value_present=False,
            exception_notes=rule.exception_notes,
            last_verified_at=rule.last_verified_at,
        )

    if band_raw is not None and band_interval is None:
        warnings.append(
            f"Unrecognized income_band ignored for rule '{rule.rule_code}'; "
            "use a canonical provisional band or exact annual_family_income."
        )

    if exact_val is not None:
        fields_used.add("annual_family_income")
        if band_interval is not None:
            fields_used.add("income_band")
            if not is_income_in_band(exact_val, band_interval):
                warnings.append(
                    "Provided annual_family_income contradicts the selected provisional "
                    "income_band; exact annual_family_income took precedence."
                )

        if rule.operator in (
            RuleOperator.LT,
            RuleOperator.LTE,
            RuleOperator.GT,
            RuleOperator.GTE,
            RuleOperator.BETWEEN,
        ):
            passed = compare_numeric_scalar(exact_val, rule.operator, rule.expected_value)
            outcome: CriterionOutcomeKind = "satisfied" if passed else "unmet"
            reason = (
                "Exact annual family income satisfies the recorded threshold."
                if passed
                else "Exact annual family income does not satisfy the recorded threshold."
            )
            return CriterionResult(
                rule_code=rule.rule_code,
                group_code=rule.group_code,
                profile_field=rule.profile_field,
                operator=rule.operator.value,
                outcome=outcome,
                is_mandatory=rule.is_mandatory,
                description=rule.description,
                reason=reason,
                source_reference=rule.source_reference,
                expected_value=_serialize_expected(rule.expected_value),
                provided_value_present=True,
                exception_notes=rule.exception_notes,
                last_verified_at=rule.last_verified_at,
            )
        # Fallback for eq/neq/in/not_in against annual_family_income.
        return _evaluate_standard_rule(rule, exact_val, True)

    if band_interval is not None:
        fields_used.add("income_band")
        warnings.append(
            "Provisional income_band used (not a verified official government threshold). "
            "Provide exact annual_family_income for precise threshold checks."
        )
        if rule.operator in (
            RuleOperator.LT,
            RuleOperator.LTE,
            RuleOperator.GT,
            RuleOperator.GTE,
            RuleOperator.BETWEEN,
        ):
            low, high = band_interval
            outcome = compare_numeric_interval(low, high, rule.operator, rule.expected_value)
            if outcome == "satisfied":
                reason = "Entire provisional income band satisfies the recorded threshold."
            elif outcome == "unmet":
                reason = "Entire provisional income band lies outside the recorded threshold."
            else:
                reason = (
                    "Provisional income band overlaps the recorded threshold; "
                    "exact annual_family_income is required."
                )
            return CriterionResult(
                rule_code=rule.rule_code,
                group_code=rule.group_code,
                profile_field=rule.profile_field,
                operator=rule.operator.value,
                outcome=outcome,
                is_mandatory=rule.is_mandatory,
                description=rule.description,
                reason=reason,
                source_reference=rule.source_reference,
                expected_value=_serialize_expected(rule.expected_value),
                provided_value_present=True,
                exception_notes=rule.exception_notes,
                last_verified_at=rule.last_verified_at,
            )
        # For non-interval operators (e.g. eq/in) on income, band alone is ambiguous.
        return CriterionResult(
            rule_code=rule.rule_code,
            group_code=rule.group_code,
            profile_field=rule.profile_field,
            operator=rule.operator.value,
            outcome="missing_information",
            is_mandatory=rule.is_mandatory,
            description=rule.description,
            reason="Exact annual_family_income is required to evaluate this rule.",
            source_reference=rule.source_reference,
            expected_value=_serialize_expected(rule.expected_value),
            provided_value_present=True,
            exception_notes=rule.exception_notes,
            last_verified_at=rule.last_verified_at,
        )

    return CriterionResult(
        rule_code=rule.rule_code,
        group_code=rule.group_code,
        profile_field=rule.profile_field,
        operator=rule.operator.value,
        outcome="missing_information",
        is_mandatory=rule.is_mandatory,
        description=rule.description,
        reason="Missing required information: provide annual_family_income or income_band.",
        source_reference=rule.source_reference,
        expected_value=_serialize_expected(rule.expected_value),
        provided_value_present=False,
        exception_notes=rule.exception_notes,
        last_verified_at=rule.last_verified_at,
    )


def _evaluate_standard_rule(
    rule: RuleDefinition,
    actual: Any,
    provided_present: bool,
) -> CriterionResult:
    op = rule.operator
    expected = rule.expected_value

    if actual is None or (isinstance(actual, str) and not actual.strip()):
        return CriterionResult(
            rule_code=rule.rule_code,
            group_code=rule.group_code,
            profile_field=rule.profile_field,
            operator=op.value,
            outcome="missing_information",
            is_mandatory=rule.is_mandatory,
            description=rule.description,
            reason=f"Missing required profile field '{rule.profile_field}'.",
            source_reference=rule.source_reference,
            expected_value=_serialize_expected(expected),
            provided_value_present=False,
            exception_notes=rule.exception_notes,
            last_verified_at=rule.last_verified_at,
        )

    passed = False
    if op is RuleOperator.EQ:
        passed = _scalars_equal(actual, expected)
    elif op is RuleOperator.NEQ:
        passed = not _scalars_equal(actual, expected)
    elif op is RuleOperator.IN:
        passed = any(_scalars_equal(actual, item) for item in expected)
    elif op is RuleOperator.NOT_IN:
        passed = all(not _scalars_equal(actual, item) for item in expected)
    elif op is RuleOperator.BOOLEAN_IS:
        if not isinstance(actual, bool):
            return CriterionResult(
                rule_code=rule.rule_code,
                group_code=rule.group_code,
                profile_field=rule.profile_field,
                operator=op.value,
                outcome="missing_information",
                is_mandatory=rule.is_mandatory,
                description=rule.description,
                reason=f"Field '{rule.profile_field}' must be a boolean value.",
                source_reference=rule.source_reference,
                expected_value=_serialize_expected(expected),
                provided_value_present=False,
                exception_notes=rule.exception_notes,
                last_verified_at=rule.last_verified_at,
            )
        passed = actual is expected
    elif op is RuleOperator.CONTAINS_ANY:
        if not isinstance(actual, (list, tuple, set)):
            actual_items = [actual]
        else:
            actual_items = list(actual)
        passed = any(
            _scalars_equal(item, exp) for item in actual_items for exp in expected
        )
    elif op in (
        RuleOperator.LT,
        RuleOperator.LTE,
        RuleOperator.GT,
        RuleOperator.GTE,
        RuleOperator.BETWEEN,
    ):
        numeric_actual = to_finite_decimal(actual)
        if numeric_actual is None:
            return CriterionResult(
                rule_code=rule.rule_code,
                group_code=rule.group_code,
                profile_field=rule.profile_field,
                operator=op.value,
                outcome="missing_information",
                is_mandatory=rule.is_mandatory,
                description=rule.description,
                reason=f"Field '{rule.profile_field}' must be a valid finite number.",
                source_reference=rule.source_reference,
                expected_value=_serialize_expected(expected),
                provided_value_present=False,
                exception_notes=rule.exception_notes,
                last_verified_at=rule.last_verified_at,
            )
        passed = compare_numeric_scalar(numeric_actual, op, expected)
    else:
        raise ValueError(f"Unsupported operator: {op}")

    return CriterionResult(
        rule_code=rule.rule_code,
        group_code=rule.group_code,
        profile_field=rule.profile_field,
        operator=op.value,
        outcome="satisfied" if passed else "unmet",
        is_mandatory=rule.is_mandatory,
        description=rule.description,
        reason=(
            f"Criterion satisfied for '{rule.profile_field}'."
            if passed
            else f"Criterion not satisfied for '{rule.profile_field}'."
        ),
        source_reference=rule.source_reference,
        expected_value=_serialize_expected(expected),
        provided_value_present=provided_present,
        exception_notes=rule.exception_notes,
        last_verified_at=rule.last_verified_at,
    )


def evaluate_rule(
    rule: RuleDefinition,
    profile: Mapping[str, Any],
    warnings: list[str],
    fields_used: set[str],
) -> CriterionResult:
    """Evaluate a single validated RuleDefinition against a student profile mapping."""
    if rule.profile_field == "annual_family_income":
        return _evaluate_income_rule(rule, profile, warnings, fields_used)

    # Also support rules explicitly authored against income_band.
    if rule.profile_field == "income_band" and rule.operator in (
        RuleOperator.EQ,
        RuleOperator.NEQ,
        RuleOperator.IN,
        RuleOperator.NOT_IN,
    ):
        band_val = profile.get("income_band")
        if band_val is not None:
            fields_used.add("income_band")
            warnings.append(
                "Provisional income_band used (not a verified official government threshold)."
            )
        return _evaluate_standard_rule(rule, band_val, band_val is not None)

    actual = extract_profile_value(profile, rule.profile_field)
    provided = actual is not None and not (isinstance(actual, str) and not actual.strip())
    if provided:
        fields_used.add(rule.profile_field)
    return _evaluate_standard_rule(rule, actual, provided)


def evaluate_group(
    group: RuleGroupDefinition,
    profile: Mapping[str, Any],
    warnings: list[str],
    fields_used: set[str],
) -> GroupEvaluationResult:
    """Evaluate a single all_of or any_of rule group deterministically."""
    if not group.rules:
        return GroupEvaluationResult(
            group_code=group.group_code,
            condition_type=group.condition_type.value,
            is_mandatory=group.is_mandatory,
            outcome="missing_information",
            criteria=(),
        )

    criteria_results = tuple(
        evaluate_rule(rule, profile, warnings, fields_used) for rule in group.rules
    )

    if group.condition_type is ConditionType.ALL_OF:
        mandatory_outcomes = [c.outcome for c in criteria_results if c.is_mandatory]
        if not mandatory_outcomes:
            outcome: CriterionOutcomeKind = "missing_information"
        elif "unmet" in mandatory_outcomes:
            outcome = "unmet"
        elif "missing_information" in mandatory_outcomes:
            outcome = "missing_information"
        else:
            outcome = "satisfied"
    else:  # ConditionType.ANY_OF
        outcomes = [c.outcome for c in criteria_results]
        if "satisfied" in outcomes:
            outcome = "satisfied"
        elif "missing_information" in outcomes:
            outcome = "missing_information"
        else:
            outcome = "unmet"

    return GroupEvaluationResult(
        group_code=group.group_code,
        condition_type=group.condition_type.value,
        is_mandatory=group.is_mandatory,
        outcome=outcome,
        criteria=criteria_results,
    )


def _build_explanation(
    status: EligibilityStatus,
    satisfied: list[CriterionResult],
    unmet: list[CriterionResult],
    missing: list[CriterionResult],
    has_mandatory_groups: bool,
) -> str:
    if not has_mandatory_groups:
        return (
            "Insufficient information: no active mandatory eligibility rule groups are "
            "configured for this scholarship. Refer to official scheme guidelines."
        )
    if status is EligibilityStatus.POTENTIALLY_ELIGIBLE:
        return (
            f"Potentially eligible: all mandatory criteria groups were satisfied "
            f"({len(satisfied)} satisfied criterion/criteria). Final approval is determined "
            "solely by the issuing government authority."
        )
    if status is EligibilityStatus.NOT_ELIGIBLE:
        return (
            f"Not eligible based on known criteria: {len(unmet)} criterion/criteria were "
            f"not met ({len(satisfied)} satisfied, {len(missing)} missing). "
            "Verify official exception clauses on the government portal."
        )
    return (
        f"Insufficient information: {len(missing)} criterion/criteria require additional "
        f"or more precise student details ({len(satisfied)} satisfied, {len(unmet)} unmet)."
    )


def evaluate_scheme(
    *,
    scholarship_id: str,
    groups: list[RuleGroupDefinition] | tuple[RuleGroupDefinition, ...],
    profile: Mapping[str, Any],
    evaluated_at: datetime | None = None,
) -> SchemeEvaluationResult:
    """Evaluate a student profile deterministically against a scholarship's rule groups."""
    timestamp = evaluated_at or datetime.now(UTC)
    warnings: list[str] = []
    fields_used: set[str] = set()

    ordered_groups = sorted(groups, key=lambda g: (g.display_order, g.group_code))
    group_results = tuple(
        evaluate_group(group, profile, warnings, fields_used) for group in ordered_groups
    )

    satisfied: list[CriterionResult] = []
    unmet: list[CriterionResult] = []
    missing: list[CriterionResult] = []
    for g_res in group_results:
        for criterion in g_res.criteria:
            if criterion.outcome == "satisfied":
                satisfied.append(criterion)
            elif criterion.outcome == "unmet":
                unmet.append(criterion)
            else:
                missing.append(criterion)

    mandatory_groups = [g for g in group_results if g.is_mandatory]
    if not mandatory_groups:
        status = EligibilityStatus.INSUFFICIENT_INFORMATION
        warnings.append(
            "No active mandatory eligibility rule groups are configured for this scholarship."
        )
    else:
        mandatory_outcomes = [g.outcome for g in mandatory_groups]
        if "unmet" in mandatory_outcomes:
            status = EligibilityStatus.NOT_ELIGIBLE
        elif "missing_information" in mandatory_outcomes:
            status = EligibilityStatus.INSUFFICIENT_INFORMATION
        else:
            status = EligibilityStatus.POTENTIALLY_ELIGIBLE

    # Deduplicate warnings while preserving deterministic order.
    deduped_warnings = tuple(dict.fromkeys(warnings))
    explanation = _build_explanation(
        status=status,
        satisfied=satisfied,
        unmet=unmet,
        missing=missing,
        has_mandatory_groups=bool(mandatory_groups),
    )

    return SchemeEvaluationResult(
        scholarship_id=scholarship_id,
        eligibility_status=status,
        status_label=ELIGIBILITY_STATUS_LABELS[status],
        evaluated_at=timestamp,
        satisfied_criteria=tuple(satisfied),
        unmet_criteria=tuple(unmet),
        missing_information=tuple(missing),
        warnings=deduped_warnings,
        explanation=explanation,
        profile_fields_used=tuple(sorted(fields_used)),
        groups=group_results,
    )
