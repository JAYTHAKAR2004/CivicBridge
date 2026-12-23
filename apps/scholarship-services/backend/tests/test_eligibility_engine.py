"""Comprehensive unit tests for the pure deterministic eligibility engine (Phase C1)."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.services.eligibility import (
    RuleValidationError,
    evaluate_group,
    evaluate_rule,
    evaluate_scheme,
    parse_rule,
    parse_rule_group,
)
from app.services.eligibility.evaluator import compare_numeric_interval
from shared.common.enums import ConditionType, EligibilityStatus, IncomeBand, RuleOperator

SOURCE_URL = "https://www.digitalgujarat.gov.in/Scholarship/Guidelines.pdf"
FIXED_TIME = datetime(2026, 12, 23, 12, 0, 0, tzinfo=UTC)


def _rule(
    rule_code: str,
    profile_field: str,
    operator: str,
    expected_value,
    *,
    group_code: str = "g1",
    is_mandatory: bool = True,
    description: str | None = None,
    source_reference: str = SOURCE_URL,
):
    return parse_rule(
        rule_code=rule_code,
        group_code=group_code,
        profile_field=profile_field,
        operator=operator,
        expected_value=expected_value,
        is_mandatory=is_mandatory,
        description=description or f"Rule {rule_code}",
        source_reference=source_reference,
        last_verified_at=FIXED_TIME,
    )


def _group(
    group_code: str,
    condition_type: str,
    rules,
    *,
    is_mandatory: bool = True,
    display_order: int = 1,
):
    return parse_rule_group(
        group_code=group_code,
        condition_type=condition_type,
        is_mandatory=is_mandatory,
        display_order=display_order,
        rules=rules,
    )


# ---------------------------------------------------------------------------
# Scalar operator tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("operator", "expected", "actual", "expected_outcome"),
    [
        # eq / neq (case-insensitive string matching)
        ("eq", "Gujarat", "gujarat", "satisfied"),
        ("eq", "Gujarat", "  GUJARAT ", "satisfied"),
        ("eq", "Gujarat", "Maharashtra", "unmet"),
        ("eq", "Gujarat", None, "missing_information"),
        ("eq", "Gujarat", "   ", "missing_information"),
        ("neq", "private", "government", "satisfied"),
        ("neq", "private", "Private", "unmet"),
        # bool vs int must NOT compare equal
        ("eq", 1, True, "unmet"),
        ("eq", True, 1, "unmet"),
        ("neq", 1, True, "satisfied"),
        # in / not_in
        ("in", ["sc", "st", "sebc"], "SEBC", "satisfied"),
        ("in", ["sc", "st", "sebc"], "general", "unmet"),
        ("not_in", ["private"], "government", "satisfied"),
        ("not_in", ["private"], "PRIVATE", "unmet"),
        # lt / lte / gt / gte (closed exact scalar comparisons)
        ("lt", 200000, 199999.99, "satisfied"),
        ("lt", 200000, 200000, "unmet"),
        ("lte", 200000, 200000, "satisfied"),
        ("lte", 200000, 200000.01, "unmet"),
        ("gt", 60, 60.01, "satisfied"),
        ("gt", 60, 60, "unmet"),
        ("gte", 60, 60, "satisfied"),
        ("gte", 60, 59.99, "unmet"),
        # between [A, B]
        ("between", [1, 4], 1, "satisfied"),
        ("between", [1, 4], 4, "satisfied"),
        ("between", [1, 4], 2, "satisfied"),
        ("between", [1, 4], 0, "unmet"),
        ("between", [1, 4], 5, "unmet"),
        # boolean_is
        ("boolean_is", True, True, "satisfied"),
        ("boolean_is", True, False, "unmet"),
        ("boolean_is", False, False, "satisfied"),
        ("boolean_is", True, "yes", "missing_information"),
        # contains_any
        ("contains_any", ["btech", "be"], ["btech", "honors"], "satisfied"),
        ("contains_any", ["btech", "be"], ["ba"], "unmet"),
        ("contains_any", ["btech", "be"], "BTech", "satisfied"),
    ],
)
def test_scalar_operators(operator, expected, actual, expected_outcome):
    field_map = {
        "eq": "domicile_state",
        "neq": "institution_type",
        "in": "reservation_category",
        "not_in": "institution_type",
        "lt": "annual_family_income",
        "lte": "annual_family_income",
        "gt": "academic_percentage",
        "gte": "academic_percentage",
        "between": "current_year_of_study",
        "boolean_is": "has_disability",
        "contains_any": "extra_scheme_attributes.tags",
    }
    field = field_map[operator]
    rule = _rule("r1", field, operator, expected)
    if field.startswith("extra_scheme_attributes."):
        profile = {"extra_scheme_attributes": {"tags": actual}}
    else:
        profile = {field: actual}

    warnings: list[str] = []
    fields_used: set[str] = set()
    result = evaluate_rule(rule, profile, warnings, fields_used)
    assert result.outcome == expected_outcome


def test_exact_income_boundary_values():
    rule_lte_2l = _rule("inc_lte", "annual_family_income", "lte", 200000)
    rule_lt_2l = _rule("inc_lt", "annual_family_income", "lt", 200000)
    rule_gte_1l = _rule("inc_gte", "annual_family_income", "gte", 100000)

    for value, expected_lte, expected_lt, expected_gte in [
        (0, "satisfied", "satisfied", "unmet"),
        (99999, "satisfied", "satisfied", "unmet"),
        (100000, "satisfied", "satisfied", "satisfied"),
        (199999.99, "satisfied", "satisfied", "satisfied"),
        (200000, "satisfied", "unmet", "satisfied"),
        (200000.01, "unmet", "unmet", "satisfied"),
    ]:
        assert evaluate_rule(rule_lte_2l, {"annual_family_income": value}, [], set()).outcome == expected_lte
        assert evaluate_rule(rule_lt_2l, {"annual_family_income": value}, [], set()).outcome == expected_lt
        assert evaluate_rule(rule_gte_1l, {"annual_family_income": value}, [], set()).outcome == expected_gte


# ---------------------------------------------------------------------------
# ACP v1.0 half-open [L, U) interval comparison semantics
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("low", "high", "operator", "expected", "outcome"),
    [
        # below_1_lakh = [0, 100000)
        (0, 100000, RuleOperator.LTE, Decimal(100000), "satisfied"),
        (0, 100000, RuleOperator.LT, Decimal(100000), "satisfied"),  # U excluded -> all x < 100000
        (0, 100000, RuleOperator.GTE, Decimal(100000), "unmet"),  # U excluded -> all x < 100000
        (0, 100000, RuleOperator.GT, Decimal(100000), "unmet"),
        (0, 100000, RuleOperator.LTE, Decimal(80000), "missing_information"),
        # 1_to_2_lakh = [100000, 200000)
        (100000, 200000, RuleOperator.LTE, Decimal(200000), "satisfied"),
        (100000, 200000, RuleOperator.LTE, Decimal(150000), "missing_information"),
        (100000, 200000, RuleOperator.LTE, Decimal(99999), "unmet"),
        (100000, 200000, RuleOperator.LT, Decimal(100000), "unmet"),
        (100000, 200000, RuleOperator.GTE, Decimal(100000), "satisfied"),
        (100000, 200000, RuleOperator.GT, Decimal(100000), "missing_information"),  # x could equal 100000
        # 2_to_3_lakh = [200000, 300000)
        (200000, 300000, RuleOperator.LTE, Decimal(250000), "missing_information"),
        (200000, 300000, RuleOperator.GT, Decimal(199999), "satisfied"),
        # above_10_lakh = [1000000, +inf)
        (1000000, None, RuleOperator.GTE, Decimal(1000000), "satisfied"),
        (1000000, None, RuleOperator.GT, Decimal(1000000), "missing_information"),  # x could equal 1000000
        (1000000, None, RuleOperator.LTE, Decimal(800000), "unmet"),
        (1000000, None, RuleOperator.LTE, Decimal(1200000), "missing_information"),
        (1000000, None, RuleOperator.LT, Decimal(1000000), "unmet"),
        # between [A, B]
        (100000, 200000, RuleOperator.BETWEEN, (Decimal(100000), Decimal(200000)), "satisfied"),
        (100000, 200000, RuleOperator.BETWEEN, (Decimal(200000), Decimal(500000)), "unmet"),
        (200000, 300000, RuleOperator.BETWEEN, (Decimal(100000), Decimal(199999)), "unmet"),
        (100000, 200000, RuleOperator.BETWEEN, (Decimal(150000), Decimal(250000)), "missing_information"),
        (1000000, None, RuleOperator.BETWEEN, (Decimal(1000000), Decimal(2000000)), "missing_information"),
        (1000000, None, RuleOperator.BETWEEN, (Decimal(0), Decimal(999999)), "unmet"),
    ],
)
def test_half_open_interval_comparisons(low, high, operator, expected, outcome):
    actual = compare_numeric_interval(
        Decimal(low),
        Decimal(high) if high is not None else None,
        operator,
        expected,
    )
    assert actual == outcome


def test_income_band_emits_provisional_warning():
    rule = _rule("inc", "annual_family_income", "lte", 250000)
    warnings: list[str] = []
    used: set[str] = set()
    result = evaluate_rule(rule, {"income_band": IncomeBand.FROM_2_TO_3_LAKH}, warnings, used)
    assert result.outcome == "missing_information"
    assert used == {"income_band"}
    assert any("Provisional income_band" in w for w in warnings)


def test_exact_income_precedence_and_contradiction_warning():
    rule = _rule("inc", "annual_family_income", "lte", 200000)
    warnings: list[str] = []
    used: set[str] = set()
    # Contradictory: exact=150000 (satisfies lte 200000), band=6_to_8_lakh (would be unmet).
    result = evaluate_rule(
        rule,
        {
            "annual_family_income": 150000,
            "income_band": IncomeBand.FROM_6_TO_8_LAKH.value,
        },
        warnings,
        used,
    )
    assert result.outcome == "satisfied"
    assert used == {"annual_family_income", "income_band"}
    assert any("contradicts" in w.lower() for w in warnings)


def test_income_band_consistent_with_exact_has_no_contradiction_warning():
    rule = _rule("inc", "annual_family_income", "lte", 200000)
    warnings: list[str] = []
    result = evaluate_rule(
        rule,
        {"annual_family_income": 150000, "income_band": "1_to_2_lakh"},
        warnings,
        set(),
    )
    assert result.outcome == "satisfied"
    assert not any("contradicts" in w.lower() for w in warnings)


def test_income_band_overlap_on_scheme_returns_insufficient_information():
    group = _group(
        "income_group",
        ConditionType.ALL_OF.value,
        [_rule("inc", "annual_family_income", "lte", 250000, group_code="income_group")],
    )
    res = evaluate_scheme(
        scholarship_id="GJ-DEMO-01",
        groups=[group],
        profile={"income_band": "2_to_3_lakh"},
        evaluated_at=FIXED_TIME,
    )
    assert res.eligibility_status is EligibilityStatus.INSUFFICIENT_INFORMATION
    assert len(res.missing_information) == 1


def test_income_band_non_interval_operator_requires_exact_income():
    rule = _rule("inc_eq", "annual_family_income", "eq", 100000)
    res = evaluate_rule(rule, {"income_band": "1_to_2_lakh"}, [], set())
    assert res.outcome == "missing_information"


# ---------------------------------------------------------------------------
# Rule group semantics (all_of / any_of) & multi-group evaluation
# ---------------------------------------------------------------------------


def test_all_of_precedence_unmet_beats_missing():
    group = _group(
        "g_all",
        "all_of",
        [
            _rule("r_ok", "domicile_state", "eq", "Gujarat", group_code="g_all"),
            _rule("r_miss", "academic_percentage", "gte", 60, group_code="g_all"),
            _rule("r_fail", "education_level", "eq", "pg", group_code="g_all"),
        ],
    )
    res = evaluate_group(
        group,
        {"domicile_state": "Gujarat", "education_level": "ug"},
        [],
        set(),
    )
    assert res.outcome == "unmet"


def test_any_of_precedence_satisfied_beats_missing_and_unmet():
    group = _group(
        "g_any",
        "any_of",
        [
            _rule("r_cat", "reservation_category", "in", ["sc", "st"], group_code="g_any"),
            _rule("r_dis", "has_disability", "boolean_is", True, group_code="g_any"),
            _rule("r_min", "is_minority", "boolean_is", True, group_code="g_any"),
        ],
    )
    # Satisfied beats missing and unmet
    assert (
        evaluate_group(group, {"reservation_category": "general", "has_disability": True}, [], set()).outcome
        == "satisfied"
    )
    # Missing beats unmet when none satisfied
    assert (
        evaluate_group(group, {"reservation_category": "general"}, [], set()).outcome
        == "missing_information"
    )
    # All unmet -> unmet
    assert (
        evaluate_group(
            group,
            {"reservation_category": "general", "has_disability": False, "is_minority": False},
            [],
            set(),
        ).outcome
        == "unmet"
    )


def test_optional_group_does_not_disqualify_mandatory_groups():
    mandatory = _group(
        "core",
        "all_of",
        [_rule("r_dom", "domicile_state", "eq", "Gujarat", group_code="core")],
        is_mandatory=True,
        display_order=1,
    )
    optional = _group(
        "bonus",
        "all_of",
        [_rule("r_pct", "academic_percentage", "gte", 90, group_code="bonus")],
        is_mandatory=False,
        display_order=2,
    )
    res = evaluate_scheme(
        scholarship_id="GJ-OPT-01",
        groups=[optional, mandatory],  # deliberately reversed order
        profile={"domicile_state": "Gujarat", "academic_percentage": 70},
        evaluated_at=FIXED_TIME,
    )
    assert res.eligibility_status is EligibilityStatus.POTENTIALLY_ELIGIBLE
    assert len(res.satisfied_criteria) == 1
    assert len(res.unmet_criteria) == 1
    assert res.profile_fields_used == ("academic_percentage", "domicile_state")


def test_zero_mandatory_groups_returns_insufficient_information():
    res = evaluate_scheme(
        scholarship_id="GJ-EMPTY-01",
        groups=[],
        profile={"domicile_state": "Gujarat"},
        evaluated_at=FIXED_TIME,
    )
    assert res.eligibility_status is EligibilityStatus.INSUFFICIENT_INFORMATION
    assert any("No active mandatory" in w for w in res.warnings)


def test_optional_rule_inside_all_of_does_not_block():
    group = _group(
        "core",
        "all_of",
        [
            _rule("r_req", "domicile_state", "eq", "Gujarat", group_code="core", is_mandatory=True),
            _rule("r_opt", "course_name", "eq", "BTech", group_code="core", is_mandatory=False),
        ],
    )
    res = evaluate_scheme(
        scholarship_id="GJ-OPT-RULE",
        groups=[group],
        profile={"domicile_state": "Gujarat"},
        evaluated_at=FIXED_TIME,
    )
    assert res.eligibility_status is EligibilityStatus.POTENTIALLY_ELIGIBLE


def test_determinism_identical_inputs_yield_identical_outputs():
    groups = [
        _group(
            "g1",
            "all_of",
            [
                _rule("r1", "study_state", "eq", "Gujarat", group_code="g1"),
                _rule("r2", "annual_family_income", "lte", 600000, group_code="g1"),
                _rule("r3", "academic_percentage", "gte", 60, group_code="g1"),
            ],
        )
    ]
    profile = {
        "study_state": "Gujarat",
        "annual_family_income": 420000,
        "academic_percentage": 78.5,
    }
    first = evaluate_scheme(
        scholarship_id="GJ-DET-01",
        groups=groups,
        profile=profile,
        evaluated_at=FIXED_TIME,
    )
    second = evaluate_scheme(
        scholarship_id="GJ-DET-01",
        groups=groups,
        profile=profile,
        evaluated_at=FIXED_TIME,
    )
    assert first == second
    assert first.eligibility_status is EligibilityStatus.POTENTIALLY_ELIGIBLE
    assert "not official government approval" in first.disclaimer.lower()


# ---------------------------------------------------------------------------
# Malformed / unsupported rule validation tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"operator": "regex_match", "expected_value": ".*"}, "Unsupported rule operator"),
        ({"profile_field": "aadhaar_number"}, "disallowed PII"),
        ({"profile_field": "extra_scheme_attributes.bank_account"}, "Unsupported rule profile_field"),
        ({"profile_field": "unknown_magic_field"}, "Unsupported rule profile_field"),
        ({"operator": "lte", "expected_value": True}, "finite numeric"),
        ({"operator": "lte", "expected_value": "not-a-number"}, "finite numeric"),
        ({"operator": "between", "expected_value": [500, 100]}, "min <= max"),
        ({"operator": "between", "expected_value": [100]}, "2-element"),
        ({"operator": "in", "expected_value": []}, "non-empty list"),
        ({"operator": "boolean_is", "expected_value": "true"}, "boolean expected_value"),
        ({"source_reference": "http://insecure.gov.in"}, "https://"),
    ],
)
def test_parse_rule_rejects_malformed_definitions(kwargs, match):
    base = {
        "rule_code": "bad_rule",
        "group_code": "g1",
        "profile_field": "annual_family_income",
        "operator": "lte",
        "expected_value": 200000,
        "is_mandatory": True,
        "description": "Bad rule",
        "source_reference": SOURCE_URL,
    }
    base.update(kwargs)
    with pytest.raises(RuleValidationError, match=match):
        parse_rule(**base)


def test_parse_rule_group_rejects_unknown_combinator():
    with pytest.raises(RuleValidationError, match="condition_type"):
        parse_rule_group(
            group_code="g1",
            condition_type="xor",
            is_mandatory=True,
            display_order=1,
        )
