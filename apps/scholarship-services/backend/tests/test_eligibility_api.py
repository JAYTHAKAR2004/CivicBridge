"""Integration tests for POST /api/v1/scholarships/{scholarship_id}/eligibility/evaluate."""

import logging
import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.api.v1.eligibility import get_eligibility_service
from app.main import create_app
from app.repositories.eligibility_repository import (
    LoadedEligibilityGroup,
    LoadedEligibilityRule,
    LoadedSchemeRules,
)
from app.services.eligibility_service import EligibilityEvaluationService

SOURCE_URL = "https://www.digitalgujarat.gov.in/Scholarship/SchemeGuide.pdf"
NOW = datetime(2026, 12, 23, 12, 0, 0, tzinfo=UTC)
DEMO_UUID = uuid.UUID("11111111-1111-4111-8111-111111111111")


class FakeEligibilityRepository:
    """In-memory fake repository matching ScholarshipEligibilityRepository interface."""

    def __init__(self, schemes: dict[str, LoadedSchemeRules]) -> None:
        self._schemes = schemes

    async def get_scheme_with_active_rules(self, identifier: str) -> LoadedSchemeRules | None:
        return self._schemes.get(identifier.strip())


def _sample_scheme() -> LoadedSchemeRules:
    return LoadedSchemeRules(
        scheme_id=DEMO_UUID,
        scheme_code="GJ-MYSY-DEMO",
        verification_status="verified",
        last_verified_at=NOW,
        groups=(
            LoadedEligibilityGroup(
                group_code="core",
                condition_type="all_of",
                is_mandatory=True,
                display_order=1,
                rules=(
                    LoadedEligibilityRule(
                        rule_code="domicile_gj",
                        group_code="core",
                        profile_field="domicile_state",
                        operator="eq",
                        expected_value="Gujarat",
                        is_mandatory=True,
                        description="Student must be domiciled in Gujarat.",
                        source_reference=SOURCE_URL,
                        last_verified_at=NOW,
                    ),
                    LoadedEligibilityRule(
                        rule_code="income_cap",
                        group_code="core",
                        profile_field="annual_family_income",
                        operator="lte",
                        expected_value=600000,
                        is_mandatory=True,
                        description="Annual family income must not exceed INR 6,00,000.",
                        source_reference=SOURCE_URL,
                        last_verified_at=NOW,
                    ),
                    LoadedEligibilityRule(
                        rule_code="min_percentage",
                        group_code="core",
                        profile_field="academic_percentage",
                        operator="gte",
                        expected_value=80,
                        is_mandatory=True,
                        description="Academic percentage must be at least 80%.",
                        source_reference=SOURCE_URL,
                        last_verified_at=NOW,
                    ),
                ),
            ),
        ),
    )


def _malformed_scheme() -> LoadedSchemeRules:
    return LoadedSchemeRules(
        scheme_id=uuid.UUID("22222222-2222-4222-8222-222222222222"),
        scheme_code="GJ-BAD-RULE",
        verification_status="draft",
        last_verified_at=NOW,
        groups=(
            LoadedEligibilityGroup(
                group_code="core",
                condition_type="all_of",
                is_mandatory=True,
                display_order=1,
                rules=(
                    LoadedEligibilityRule(
                        rule_code="bad_op",
                        group_code="core",
                        profile_field="annual_family_income",
                        operator="unsupported_op",
                        expected_value=500000,
                        is_mandatory=True,
                        description="Malformed operator rule.",
                        source_reference=SOURCE_URL,
                        last_verified_at=NOW,
                    ),
                ),
            ),
        ),
    )


@pytest.fixture()
def client():
    sample = _sample_scheme()
    bad = _malformed_scheme()
    fake_repo = FakeEligibilityRepository(
        {
            sample.scheme_code: sample,
            str(sample.scheme_id): sample,
            bad.scheme_code: bad,
        }
    )
    app = create_app()
    app.dependency_overrides[get_eligibility_service] = lambda: EligibilityEvaluationService(
        fake_repo  # type: ignore[arg-type]
    )
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_evaluate_potentially_eligible_by_scheme_code(client: TestClient):
    response = client.post(
        "/api/v1/scholarships/GJ-MYSY-DEMO/eligibility/evaluate",
        json={
            "student_profile": {
                "domicile_state": "Gujarat",
                "annual_family_income": 450000,
                "academic_percentage": 85.5,
            }
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["scholarship_id"] == "GJ-MYSY-DEMO"
    assert body["eligibility_status"] == "potentially_eligible"
    assert body["status_label"] == "Potentially eligible"
    assert body["evaluated_at"]
    assert len(body["satisfied_criteria"]) == 3
    assert body["unmet_criteria"] == []
    assert body["missing_information"] == []
    assert body["profile_fields_used"] == [
        "academic_percentage",
        "annual_family_income",
        "domicile_state",
    ]
    assert "not official government approval" in body["disclaimer"].lower()


def test_evaluate_accepts_uuid_identifier(client: TestClient):
    response = client.post(
        f"/api/v1/scholarships/{DEMO_UUID}/eligibility/evaluate",
        json={
            "student_profile": {
                "domicile_state": "Gujarat",
                "annual_family_income": 750000,
                "academic_percentage": 85,
            }
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["eligibility_status"] == "not_eligible"
    assert [c["rule_code"] for c in body["unmet_criteria"]] == ["income_cap"]


def test_evaluate_insufficient_information_with_overlapping_income_band(client: TestClient):
    # 6_to_8_lakh is [600000, 800000), which overlaps lte 600000 (600000 passes, 700000 fails).
    response = client.post(
        "/api/v1/scholarships/GJ-MYSY-DEMO/eligibility/evaluate",
        json={
            "student_profile": {
                "domicile_state": "Gujarat",
                "income_band": "6_to_8_lakh",
                "academic_percentage": 85,
            }
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["eligibility_status"] == "insufficient_information"
    assert [c["rule_code"] for c in body["missing_information"]] == ["income_cap"]
    assert body["unmet_criteria"] == []
    assert any("provisional income_band" in w.lower() for w in body["warnings"])


def test_evaluate_non_overlapping_income_band_satisfies_cap(client: TestClient):
    # 3_to_6_lakh is [300000, 600000), entirely <= 600000.
    response = client.post(
        "/api/v1/scholarships/GJ-MYSY-DEMO/eligibility/evaluate",
        json={
            "student_profile": {
                "domicile_state": "Gujarat",
                "income_band": "3_to_6_lakh",
                "academic_percentage": 85,
            }
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["eligibility_status"] == "potentially_eligible"
    assert len(body["satisfied_criteria"]) == 3
    assert any("provisional income_band" in w.lower() for w in body["warnings"])


def test_evaluate_unknown_scholarship_returns_404(client: TestClient):
    response = client.post(
        "/api/v1/scholarships/NON-EXISTENT/eligibility/evaluate",
        json={"student_profile": {"domicile_state": "Gujarat"}},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SCHOLARSHIP_NOT_FOUND"


@pytest.mark.parametrize(
    "student_profile",
    [
        {"aadhaar_number": "123456789012"},
        {"pan_number": "ABCDE1234F"},
        {"unknown_field": "abc"},
        {"annual_family_income": -100},
        {"annual_family_income": True},
        {"academic_percentage": 105},
        {"academic_percentage": False},
        {"current_year_of_study": 9},
        {"current_year_of_study": True},
        {"extra_scheme_attributes": {"aadhaar": "1234"}},
    ],
)
def test_evaluate_rejects_invalid_and_pii_inputs_with_422(
    client: TestClient, student_profile: dict
):
    response = client.post(
        "/api/v1/scholarships/GJ-MYSY-DEMO/eligibility/evaluate",
        json={"student_profile": student_profile},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_evaluate_malformed_stored_rule_fails_safely_with_500(client: TestClient):
    response = client.post(
        "/api/v1/scholarships/GJ-BAD-RULE/eligibility/evaluate",
        json={"student_profile": {"annual_family_income": 200000}},
    )
    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "RULE_CONFIGURATION_ERROR"
    assert "unsupported_op" not in str(body)
    assert "traceback" not in str(body).lower()


def test_evaluate_logs_never_contain_student_income_or_profile_values(
    client: TestClient, caplog: pytest.LogCaptureFixture
):
    secret_income = 432198
    secret_course = "UniqueAerospaceToken99"
    with caplog.at_level(logging.INFO):
        response = client.post(
            "/api/v1/scholarships/GJ-MYSY-DEMO/eligibility/evaluate",
            json={
                "student_profile": {
                    "domicile_state": "Gujarat",
                    "annual_family_income": secret_income,
                    "academic_percentage": 88,
                    "course_name": secret_course,
                }
            },
        )
    assert response.status_code == 200
    combined_logs = " ".join(
        f"{rec.getMessage()} {getattr(rec, 'extra_data', '')}" for rec in caplog.records
    )
    assert str(secret_income) not in combined_logs
    assert secret_course not in combined_logs
    assert "GJ-MYSY-DEMO" in combined_logs
