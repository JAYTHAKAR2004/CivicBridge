"""Unit and PostgreSQL integration tests for Document Guidance API (Phase C4)."""

import asyncio
import os
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.v1.scholarships import get_document_service
from app.db.seeds.seed_scholarships import seed_official_scholarships
from app.db.session import get_db_session
from app.main import create_app
from app.repositories.scholarship_repository import (
    DiscoveryDocumentRow,
    DiscoverySourceRow,
    SchemeDocumentsRow,
)
from app.services.document_service import DocumentGuidanceService

RUN_PG_TESTS = os.getenv("RUN_POSTGRES_INTEGRATION_TESTS") == "1"
NOW = datetime(2026, 12, 23, 12, 0, 0, tzinfo=UTC)
OLD_VERIFIED = NOW - timedelta(days=120)


class FakeDocumentRepository:
    """In-memory fake repository implementing get_scholarship_documents."""

    def __init__(self) -> None:
        src = DiscoverySourceRow(
            portal_name="MYSY Portal",
            authority="Government of Gujarat",
            official_url="https://mysy.guj.nic.in",
            source_type="portal_page",
            last_verified_at=NOW,
        )
        self.schemes: dict[str, SchemeDocumentsRow] = {
            "GJ-DOCS-DEMO": SchemeDocumentsRow(
                scheme_code="GJ-DOCS-DEMO",
                name="Demo Scheme With Mixed Docs",
                official_application_url="https://mysy.guj.nic.in",
                application_steps=[],
                verification_status="verified",
                last_verified_at=NOW,
                documents=(
                    # Intentionally put optional first to verify mandatory-first sorting.
                    DiscoveryDocumentRow(
                        document_code="hostel_receipt",
                        document_name="Hostel Receipt",
                        is_mandatory=False,
                        condition_note="Required only if claiming hostel aid.",
                        purpose="Verify hostel stay.",
                        official_instruction_ref=None,
                        source_reference="https://mysy.guj.nic.in",
                        last_verified_at=NOW,
                        localized_names={"gu": "હોસ્ટેલ રસીદ"},
                    ),
                    DiscoveryDocumentRow(
                        document_code="income_cert",
                        document_name="Income Certificate",
                        is_mandatory=True,
                        condition_note=None,
                        purpose="Verify annual family income limit.",
                        official_instruction_ref="https://mysy.guj.nic.in",
                        source_reference="https://mysy.guj.nic.in",
                        last_verified_at=NOW,
                        localized_names={},
                    ),
                    DiscoveryDocumentRow(
                        document_code="missing_meta_doc",
                        document_name="Admission Letter",
                        is_mandatory=True,
                        condition_note=None,
                        purpose=None,
                        official_instruction_ref=None,
                        source_reference="https://mysy.guj.nic.in",
                        last_verified_at=NOW,
                        localized_names={"hi": "प्रवेश पत्र"},
                    ),
                ),
                official_sources=(src,),
            ),
            "GJ-EMPTY-DOCS": SchemeDocumentsRow(
                scheme_code="GJ-EMPTY-DOCS",
                name="Demo Scheme Without Documents",
                official_application_url="https://mysy.guj.nic.in",
                application_steps=[],
                verification_status="verified",
                last_verified_at=OLD_VERIFIED,
                documents=(),
                official_sources=(src,),
            ),
        }

    async def get_scholarship_documents(self, identifier: str) -> SchemeDocumentsRow | None:
        return self.schemes.get(identifier.strip())


@pytest.fixture()
def fake_doc_client():
    repo = FakeDocumentRepository()
    app = create_app()
    app.dependency_overrides[get_document_service] = lambda: DocumentGuidanceService(
        repo  # type: ignore[arg-type]
    )
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_get_documents_full_ordering_counts_and_null_unrecorded_fields(fake_doc_client: TestClient):
    res = fake_doc_client.get("/api/v1/scholarships/GJ-DOCS-DEMO/documents")
    assert res.status_code == 200
    body = res.json()

    assert body["scholarship_id"] == "GJ-DOCS-DEMO"
    assert body["scheme_name"] == "Demo Scheme With Mixed Docs"
    assert body["language"] == "en"
    assert body["total_documents"] == 3
    assert body["mandatory_count"] == 2
    assert body["optional_count"] == 1
    assert "id" not in body  # no internal DB UUID leaked
    assert body["official_sources"][0]["official_url"].startswith("https://")
    assert "never requests aadhaar" in body["disclaimer"].lower()

    docs = body["documents"]
    # Mandatory sorted alphabetically first, then optional.
    assert [d["document_code"] for d in docs] == [
        "missing_meta_doc",
        "income_cert",
        "hostel_receipt",
    ]
    assert all("id" not in d for d in docs)

    # Check missing metadata stays null and never fabricated.
    admission = docs[0]
    assert admission["description"] is None
    assert admission["issuing_authority"] is None
    assert admission["accepted_formats"] is None
    assert admission["instructions"] is None
    assert admission["official_instruction_ref"] is None
    assert admission["translation_fallback"] is False

    # Income cert maps purpose -> description and preserves verified instruction URL.
    income = docs[1]
    assert income["description"] == "Verify annual family income limit."
    assert income["official_instruction_ref"] == "https://mysy.guj.nic.in"
    assert income["condition_note"] is None

    # Conditional optional document keeps condition_note separate from instructions.
    hostel = docs[2]
    assert hostel["is_mandatory"] is False
    assert hostel["condition_note"] == "Required only if claiming hostel aid."
    assert hostel["instructions"] is None


def test_get_documents_mandatory_and_optional_filters(fake_doc_client: TestClient):
    mand = fake_doc_client.get(
        "/api/v1/scholarships/GJ-DOCS-DEMO/documents", params={"is_mandatory": "true"}
    )
    assert mand.status_code == 200
    mbody = mand.json()
    assert mbody["total_documents"] == 2
    assert mbody["mandatory_count"] == 2
    assert mbody["optional_count"] == 0
    assert all(d["is_mandatory"] is True for d in mbody["documents"])

    opt = fake_doc_client.get(
        "/api/v1/scholarships/GJ-DOCS-DEMO/documents", params={"is_mandatory": "false"}
    )
    assert opt.status_code == 200
    obody = opt.json()
    assert obody["total_documents"] == 1
    assert obody["mandatory_count"] == 0
    assert obody["optional_count"] == 1
    assert [d["document_code"] for d in obody["documents"]] == ["hostel_receipt"]


def test_get_documents_gujarati_and_hindi_localization_with_fallback(fake_doc_client: TestClient):
    gu_res = fake_doc_client.get(
        "/api/v1/scholarships/GJ-DOCS-DEMO/documents", params={"lang": "gu"}
    )
    assert gu_res.status_code == 200
    gu_docs = {d["document_code"]: d for d in gu_res.json()["documents"]}
    assert gu_res.json()["language"] == "gu"
    assert gu_docs["hostel_receipt"]["document_name"] == "હોસ્ટેલ રસીદ"
    assert gu_docs["hostel_receipt"]["translation_fallback"] is False
    assert gu_docs["income_cert"]["document_name"] == "Income Certificate"
    assert gu_docs["income_cert"]["translation_fallback"] is True

    hi_res = fake_doc_client.get(
        "/api/v1/scholarships/GJ-DOCS-DEMO/documents", params={"lang": "hi"}
    )
    assert hi_res.status_code == 200
    hi_docs = {d["document_code"]: d for d in hi_res.json()["documents"]}
    assert hi_res.json()["language"] == "hi"
    assert hi_docs["missing_meta_doc"]["document_name"] == "प्रवेश पत्र"
    assert hi_docs["missing_meta_doc"]["translation_fallback"] is False
    assert hi_docs["income_cert"]["translation_fallback"] is True


def test_get_documents_empty_and_staleness(fake_doc_client: TestClient):
    res = fake_doc_client.get("/api/v1/scholarships/GJ-EMPTY-DOCS/documents")
    assert res.status_code == 200
    body = res.json()
    assert body["documents"] == []
    assert body["total_documents"] == 0
    assert body["mandatory_count"] == 0
    assert body["optional_count"] == 0
    assert body["is_stale"] is True
    assert body["staleness_warning"] is not None


def test_get_documents_missing_or_draft_returns_404(fake_doc_client: TestClient):
    for code in ("DOES-NOT-EXIST", "IN-AICTE-SAKSHAM-DEG"):
        res = fake_doc_client.get(f"/api/v1/scholarships/{code}/documents")
        assert res.status_code == 404
        assert res.json()["error"]["code"] == "SCHOLARSHIP_NOT_FOUND"


@pytest.mark.parametrize(
    "params",
    [
        {"lang": "fr"},
        {"lang": "gujarati"},
        {"is_mandatory": "maybe"},
    ],
)
def test_get_documents_invalid_query_params_return_422(fake_doc_client: TestClient, params):
    res = fake_doc_client.get("/api/v1/scholarships/GJ-DOCS-DEMO/documents", params=params)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


# ---------------------------------------------------------------------------
# Live PostgreSQL integration tests using actual Phase C2 seed records
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not RUN_PG_TESTS, reason="Set RUN_POSTGRES_INTEGRATION_TESTS=1 to run against Postgres")
def test_postgres_documents_endpoint_with_phase_c2_seed():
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

    expected_counts = {
        "GJ-MYSY-UG": (7, 6, 1),
        "GJ-PMS-SC": (7, 7, 0),
        "GJ-PMS-ST": (7, 7, 0),
        "IN-AICTE-PRAGATI-DEG": (6, 6, 0),
        "IN-PM-USP-CSSS": (5, 5, 0),
    }

    try:
        with TestClient(app) as client:
            for code, (total, mandatory, optional) in expected_counts.items():
                res = client.get(f"/api/v1/scholarships/{code}/documents")
                assert res.status_code == 200, code
                body = res.json()
                assert body["scholarship_id"] == code
                assert body["total_documents"] == total
                assert body["mandatory_count"] == mandatory
                assert body["optional_count"] == optional
                assert len(body["documents"]) == total
                assert body["official_sources"]
                assert all(
                    s["official_url"].startswith("https://") for s in body["official_sources"]
                )
                assert all(
                    d["issuing_authority"] is None and d["accepted_formats"] is None
                    for d in body["documents"]
                )

            # Mandatory & optional filters on GJ-MYSY-UG
            mysy_opt = client.get(
                "/api/v1/scholarships/GJ-MYSY-UG/documents",
                params={"is_mandatory": "false"},
            )
            assert mysy_opt.status_code == 200
            assert mysy_opt.json()["total_documents"] == 1
            assert mysy_opt.json()["documents"][0]["document_code"] == "hostel_fee_receipt"
            assert mysy_opt.json()["documents"][0]["condition_note"]

            # Language fallbacks on unlocalized Phase C2 seed rows
            for lang in ("gu", "hi"):
                lres = client.get(
                    "/api/v1/scholarships/GJ-MYSY-UG/documents", params={"lang": lang}
                )
                assert lres.status_code == 200
                assert lres.json()["language"] == lang
                assert all(d["translation_fallback"] is True for d in lres.json()["documents"])

            # Draft scheme returns 404
            draft = client.get("/api/v1/scholarships/IN-AICTE-SAKSHAM-DEG/documents")
            assert draft.status_code == 404
            assert draft.json()["error"]["code"] == "SCHOLARSHIP_NOT_FOUND"
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())
