"""Unit and PostgreSQL integration tests for Scholarship Discovery API (Phase C3)."""

import asyncio
import os
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.v1.scholarships import get_discovery_service
from app.db.seeds.seed_scholarships import seed_official_scholarships
from app.db.session import get_db_session
from app.main import create_app
from app.repositories.scholarship_repository import (
    DiscoveryDetailRow,
    DiscoveryDocumentRow,
    DiscoveryFilterOptionsRow,
    DiscoveryRuleGroupRow,
    DiscoveryRuleRow,
    DiscoverySourceRow,
    DiscoverySummaryRow,
    ScholarshipListFilters,
    ScholarshipSortOption,
    _escape_like,
)
from app.services.discovery_service import ScholarshipDiscoveryService

RUN_PG_TESTS = os.getenv("RUN_POSTGRES_INTEGRATION_TESTS") == "1"
NOW = datetime(2026, 12, 23, 12, 0, 0, tzinfo=UTC)
OLD_VERIFIED = NOW - timedelta(days=120)


class FakeDiscoveryRepository:
    """In-memory fake repository matching ScholarshipDiscoveryRepository interface."""

    def __init__(self) -> None:
        self.last_filters: ScholarshipListFilters | None = None
        self.src = DiscoverySourceRow(
            portal_name="MYSY Portal",
            authority="Government of Gujarat",
            official_url="https://mysy.guj.nic.in",
            source_type="portal_page",
            last_verified_at=NOW,
        )
        self.items = [
            DiscoverySummaryRow(
                scheme_code="GJ-MYSY-UG",
                name="Mukhyamantri Yuva Swavalamban Yojana (MYSY)",
                summary="Gujarat merit-cum-means UG scholarship.",
                provider="Government of Gujarat",
                coverage="gujarat_state",
                categories=("merit", "means"),
                education_levels=("ug",),
                financial_benefits={"currency": "INR"},
                income_ceiling_inr=Decimal(600000),
                application_deadline=None,
                deadline_status="needs_reverification",
                official_scheme_url="https://mysy.guj.nic.in",
                official_application_url="https://mysy.guj.nic.in",
                primary_source_url="https://mysy.guj.nic.in",
                verification_status="verified",
                last_verified_at=NOW,
            ),
            DiscoverySummaryRow(
                scheme_code="IN-STALE-DEMO",
                name="Stale Demo Scholarship",
                summary="Older verification timestamp example.",
                provider="Example Authority",
                coverage="central",
                categories=("merit",),
                education_levels=("pg",),
                financial_benefits={"currency": "INR"},
                income_ceiling_inr=Decimal(300000),
                application_deadline=date(2026, 12, 31),
                deadline_status="published",
                official_scheme_url="https://scholarships.gov.in",
                official_application_url="https://scholarships.gov.in",
                primary_source_url="https://scholarships.gov.in",
                verification_status="verified",
                last_verified_at=OLD_VERIFIED,
            ),
        ]

    async def list_scholarships(
        self, filters: ScholarshipListFilters
    ) -> tuple[list[DiscoverySummaryRow], int]:
        self.last_filters = filters
        if filters.query == "NO_MATCH_TOKEN":
            return [], 0
        return self.items, len(self.items)

    async def get_scholarship_detail(self, identifier: str) -> DiscoveryDetailRow | None:
        if identifier != "GJ-MYSY-UG":
            return None
        return DiscoveryDetailRow(
            scheme_code="GJ-MYSY-UG",
            name="Mukhyamantri Yuva Swavalamban Yojana (MYSY)",
            summary="Gujarat merit-cum-means UG scholarship.",
            provider="Government of Gujarat",
            coverage="gujarat_state",
            categories=("merit", "means"),
            education_levels=("ug",),
            financial_benefits={"currency": "INR"},
            income_ceiling_inr=Decimal(600000),
            income_ceiling_operator="lte",
            application_start=None,
            application_deadline=None,
            deadline_status="needs_reverification",
            official_scheme_url="https://mysy.guj.nic.in",
            official_application_url="https://mysy.guj.nic.in",
            verification_status="verified",
            last_verified_at=NOW,
            primary_source=self.src,
            rule_groups=(
                DiscoveryRuleGroupRow(
                    group_code="core_eligibility",
                    condition_type="all_of",
                    is_mandatory=True,
                    display_order=1,
                    description="Core criteria",
                    rules=(
                        DiscoveryRuleRow(
                            rule_code="mysy_income_cap",
                            profile_field="annual_family_income",
                            operator="lte",
                            expected_value=600000,
                            is_mandatory=True,
                            description="Income <= 6L",
                            exception_notes=None,
                            source_reference="https://mysy.guj.nic.in",
                            last_verified_at=NOW,
                        ),
                    ),
                ),
            ),
            documents=(
                DiscoveryDocumentRow(
                    document_code="income_certificate",
                    document_name="Income Certificate",
                    is_mandatory=True,
                    condition_note=None,
                    purpose="Verify income limit.",
                    official_instruction_ref=None,
                    source_reference="https://mysy.guj.nic.in",
                    last_verified_at=NOW,
                ),
            ),
            official_sources=(self.src,),
        )

    async def get_filter_options(self, *, include_stale: bool = False) -> DiscoveryFilterOptionsRow:
        return DiscoveryFilterOptionsRow(
            coverage_options=("central", "gujarat_state"),
            education_levels=("pg", "ug"),
            categories=("means", "merit"),
            verification_statuses=("verified", "stale") if include_stale else ("verified",),
            deadline_statuses=("needs_reverification", "published"),
            min_income_ceiling_inr=Decimal(300000),
            max_income_ceiling_inr=Decimal(600000),
            total_discoverable_schemes=2,
        )


@pytest.fixture()
def fake_client():
    repo = FakeDiscoveryRepository()
    app = create_app()
    app.dependency_overrides[get_discovery_service] = lambda: ScholarshipDiscoveryService(
        repo  # type: ignore[arg-type]
    )
    with TestClient(app) as client:
        yield client, repo
    app.dependency_overrides.clear()


def test_escape_like_escapes_sql_wildcards():
    assert _escape_like(r"50%_match\test") == r"50\%\_match\\test"


def test_list_scholarships_returns_paginated_envelope_and_staleness(fake_client):
    client, repo = fake_client
    res = client.get(
        "/api/v1/scholarships",
        params={
            "q": "  MYSY ",
            "education_level": "ug",
            "coverage": "gujarat_state",
            "category": "merit",
            "income_ceiling": 400000,
            "sort": "income_ceiling_desc",
            "page": 1,
            "page_size": 10,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["pagination"] == {
        "page": 1,
        "page_size": 10,
        "total_items": 2,
        "total_pages": 1,
    }
    assert repo.last_filters is not None
    assert repo.last_filters.query == "MYSY"
    assert repo.last_filters.sort is ScholarshipSortOption.INCOME_CEILING_DESC
    assert body["items"][0]["is_stale"] is False
    assert body["items"][1]["is_stale"] is True
    assert body["items"][1]["staleness_warning"] is not None
    assert "id" not in body["items"][0]  # no internal DB UUID leaked


def test_list_scholarships_empty_result(fake_client):
    client, _ = fake_client
    res = client.get("/api/v1/scholarships", params={"q": "NO_MATCH_TOKEN"})
    assert res.status_code == 200
    assert res.json()["items"] == []
    assert res.json()["pagination"]["total_items"] == 0
    assert res.json()["pagination"]["total_pages"] == 0


def test_filters_route_not_captured_as_scholarship_id(fake_client):
    client, _ = fake_client
    res = client.get("/api/v1/scholarships/filters")
    assert res.status_code == 200
    body = res.json()
    assert body["coverage_options"] == ["central", "gujarat_state"]
    assert body["income_ceiling_range"] == {"min_inr": 300000, "max_inr": 600000}
    assert "draft" not in body["verification_statuses"]
    assert "income_ceiling_asc" in body["sort_options"]


def test_detail_endpoint_returns_provenance_and_c1_link(fake_client):
    client, _ = fake_client
    res = client.get("/api/v1/scholarships/GJ-MYSY-UG")
    assert res.status_code == 200
    body = res.json()
    assert body["scholarship_id"] == "GJ-MYSY-UG"
    assert body["income_ceiling_inr"] == 600000
    assert body["income_ceiling_operator"] == "lte"
    assert body["application_deadline"] is None
    assert body["deadline_status"] == "needs_reverification"
    assert body["primary_source"]["official_url"].startswith("https://")
    assert body["official_sources"][0]["official_url"].startswith("https://")
    assert body["eligibility_evaluation_endpoint"] == (
        "/api/v1/scholarships/GJ-MYSY-UG/eligibility/evaluate"
    )
    assert body["eligibility_criteria"][0]["rules"][0]["rule_code"] == "mysy_income_cap"
    assert body["required_documents"][0]["document_code"] == "income_certificate"


def test_detail_endpoint_404_for_unknown_or_draft(fake_client):
    client, _ = fake_client
    res = client.get("/api/v1/scholarships/IN-AICTE-SAKSHAM-DEG")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "SCHOLARSHIP_NOT_FOUND"


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page_size": 51},
        {"page_size": 0},
        {"income_ceiling": -1},
        {"status": "draft"},
        {"sort": "name; DROP TABLE scholarship_schemes"},
        {"education_level": "phd"},
        {"coverage": "mars"},
        {"category": "invalid"},
    ],
)
def test_list_scholarships_rejects_invalid_filters_with_422(fake_client, params):
    client, _ = fake_client
    res = client.get("/api/v1/scholarships", params=params)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


# ---------------------------------------------------------------------------
# Live PostgreSQL integration tests using actual Phase C2 seed records
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not RUN_PG_TESTS, reason="Set RUN_POSTGRES_INTEGRATION_TESTS=1 to run against Postgres")
def test_postgres_discovery_end_to_end_with_phase_c2_seed():
    db_url = os.environ["SCHOLARSHIPS_DATABASE_URL"]
    engine = create_async_engine(db_url, poolclass=NullPool, future=True)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def _seed() -> None:
        async with factory() as session, session.begin():
            await seed_official_scholarships(session)

    asyncio.run(_seed())

    async def _override_session():
        async with factory() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_db_session] = _override_session

    try:
        with TestClient(app) as client:
            # 1. Normal discovery excludes draft (IN-AICTE-SAKSHAM-DEG) -> exactly 5 verified
            all_res = client.get("/api/v1/scholarships")
            assert all_res.status_code == 200
            all_body = all_res.json()
            codes = [item["scheme_code"] for item in all_body["items"]]
            assert all_body["pagination"]["total_items"] == 5
            assert "IN-AICTE-SAKSHAM-DEG" not in codes

            # 2. Draft detail returns 404
            draft_detail = client.get("/api/v1/scholarships/IN-AICTE-SAKSHAM-DEG")
            assert draft_detail.status_code == 404

            # 3. Search & SQL-injection safety
            mysy_search = client.get("/api/v1/scholarships", params={"q": "mysy"})
            assert [i["scheme_code"] for i in mysy_search.json()["items"]] == ["GJ-MYSY-UG"]

            sqli_search = client.get(
                "/api/v1/scholarships", params={"q": "%' OR 1=1 --"}
            )
            assert sqli_search.status_code == 200
            assert sqli_search.json()["items"] == []

            # 4. Education level, coverage, category, and income_ceiling filters
            pg_res = client.get("/api/v1/scholarships", params={"education_level": "pg"})
            assert {i["scheme_code"] for i in pg_res.json()["items"]} == {
                "GJ-PMS-SC",
                "GJ-PMS-ST",
                "IN-PM-USP-CSSS",
            }

            gj_res = client.get("/api/v1/scholarships", params={"coverage": "gujarat_state"})
            assert {i["scheme_code"] for i in gj_res.json()["items"]} == {
                "GJ-MYSY-UG",
                "GJ-PMS-SC",
                "GJ-PMS-ST",
            }

            gender_res = client.get("/api/v1/scholarships", params={"category": "gender_specific"})
            assert [i["scheme_code"] for i in gender_res.json()["items"]] == [
                "IN-AICTE-PRAGATI-DEG"
            ]

            inc_5l = client.get("/api/v1/scholarships", params={"income_ceiling": 500000})
            assert {i["scheme_code"] for i in inc_5l.json()["items"]} == {
                "GJ-MYSY-UG",
                "IN-AICTE-PRAGATI-DEG",
            }

            # 5. Sorting (deadline_asc puts published 2026-12-31 first; income_ceiling_asc/desc)
            dl_asc = client.get("/api/v1/scholarships", params={"sort": "deadline_asc"})
            assert dl_asc.json()["items"][0]["scheme_code"] == "IN-PM-USP-CSSS"
            assert dl_asc.json()["items"][0]["application_deadline"] == "2026-12-31"

            inc_asc = client.get("/api/v1/scholarships", params={"sort": "income_ceiling_asc"})
            assert inc_asc.json()["items"][0]["income_ceiling_inr"] == 250000
            assert inc_asc.json()["items"][-1]["income_ceiling_inr"] == 800000

            inc_desc = client.get("/api/v1/scholarships", params={"sort": "income_ceiling_desc"})
            assert inc_desc.json()["items"][0]["income_ceiling_inr"] == 800000

            # 6. Pagination
            p1 = client.get("/api/v1/scholarships", params={"page": 1, "page_size": 2}).json()
            p3 = client.get("/api/v1/scholarships", params={"page": 3, "page_size": 2}).json()
            assert len(p1["items"]) == 2
            assert len(p3["items"]) == 1
            assert p1["pagination"]["total_pages"] == 3

            # 7. Filters endpoint reflects real DB values
            filters_res = client.get("/api/v1/scholarships/filters")
            assert filters_res.status_code == 200
            fbody = filters_res.json()
            assert fbody["total_discoverable_schemes"] == 5
            assert fbody["income_ceiling_range"] == {"min_inr": 250000, "max_inr": 800000}
            assert "disability" not in fbody["categories"]  # only in draft Saksham
            assert "draft" not in fbody["verification_statuses"]

            # 8. Detail -> Phase C1 handoff integration
            detail = client.get("/api/v1/scholarships/GJ-MYSY-UG")
            assert detail.status_code == 200
            dbody = detail.json()
            assert dbody["application_deadline"] is None
            assert dbody["official_sources"]
            assert all(s["official_url"].startswith("https://") for s in dbody["official_sources"])
            eval_url = dbody["eligibility_evaluation_endpoint"]
            eval_res = client.post(
                eval_url,
                json={
                    "student_profile": {
                        "study_state": "Gujarat",
                        "education_level": "ug",
                        "annual_family_income": 450000,
                        "extra_scheme_attributes": {"class12_percentile": 84.5},
                    }
                },
            )
            assert eval_res.status_code == 200
            assert eval_res.json()["eligibility_status"] == "potentially_eligible"
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())
