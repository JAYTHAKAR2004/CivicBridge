"""Phase A foundation tests for Citizen Portal backend."""

import ast
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy import CheckConstraint, Index, UniqueConstraint

from app.core.config import Settings
from app.core.logging import REDACTED, redact_value
from app.db.base import Base
from app.main import create_app
import app.models  # noqa: F401
from shared.common.constants import (
    DEFAULT_SEARCH_TOP_K,
    INCOME_BAND_INTERVALS,
    MAX_DELEGATED_REQUEST_CHARS,
    MAX_SEARCH_TOP_K,
    MIN_SEARCH_TOP_K,
)
from shared.common.enums import ConsentDecision, EligibilityStatus, IncomeBand
from shared.schemas.common import ErrorEnvelope, HealthResponse, ReadinessResponse


EXPECTED_TABLES = {
    "users",
    "user_sessions",
    "student_profiles",
    "saved_scholarships",
    "saved_scholarship_checklist_items",
    "consent_records",
    "audit_logs",
}


def test_app_startup_and_liveness() -> None:
    app = create_app()
    client = TestClient(app)

    for path in ("/health", "/api/v1/health/live"):
        response = client.get(path)
        assert response.status_code == 200
        body = HealthResponse.model_validate(response.json())
        assert body.status == "ok"
        assert body.service == "citizen-portal-backend"
        assert response.headers["X-Request-ID"].startswith("req_")
        assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_readiness_ok_when_db_healthy() -> None:
    app = create_app()
    client = TestClient(app)

    with patch("app.services.health_service.check_database_ready", new=AsyncMock(return_value=(True, "ok"))):
        for path in ("/ready", "/api/v1/health/ready"):
            response = client.get(path)
            assert response.status_code == 200
            body = ReadinessResponse.model_validate(response.json())
            assert body.status == "ready"
            assert body.checks == {"database": "ok"}


def test_readiness_503_when_db_unavailable() -> None:
    app = create_app()
    client = TestClient(app)

    with patch(
        "app.services.health_service.check_database_ready",
        new=AsyncMock(return_value=(False, "ConnectionRefusedError")),
    ):
        response = client.get("/ready")
        assert response.status_code == 503
        body = ReadinessResponse.model_validate(response.json())
        assert body.status == "degraded"
        assert body.checks["database"] == "ConnectionRefusedError"


def test_not_found_uses_error_envelope() -> None:
    client = TestClient(create_app())
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    envelope = ErrorEnvelope.model_validate(response.json())
    assert envelope.error.code == "NOT_FOUND"
    assert envelope.error.request_id


def test_settings_validation() -> None:
    valid = Settings(
        portal_database_url="postgresql+asyncpg://u:p@127.0.0.1:5432/civicbridge_portal_db",
        portal_session_secret="a" * 32,
        portal_allowed_origins="http://127.0.0.1:3000, https://portal.example",
    )
    assert valid.allowed_origins_list == ["http://127.0.0.1:3000", "https://portal.example"]

    with pytest.raises(ValidationError):
        Settings(portal_database_url="mysql://u:p@127.0.0.1/db")

    with pytest.raises(ValidationError):
        Settings(portal_session_secret="short")


def test_log_redaction() -> None:
    sample = {
        "authorization": "Bearer sk-1234567890abcdef1234",
        "cookie": "session=raw_value",
        "token_hash": "abc",
        "email": "student@example.edu",
        "note": "leaked AIzaSyABCDEFGH1234567890 and Bearer xyz123456",
        "safe_field": "gujarat_state",
    }
    redacted = redact_value(sample)
    assert redacted["authorization"] == REDACTED
    assert redacted["cookie"] == REDACTED
    assert redacted["token_hash"] == REDACTED
    assert redacted["email"] == REDACTED
    assert "AIza" not in redacted["note"]
    assert "Bearer" not in redacted["note"]
    assert redacted["safe_field"] == "gujarat_state"


def test_shared_contracts_importable() -> None:
    assert len(INCOME_BAND_INTERVALS) == len(IncomeBand)
    assert DEFAULT_SEARCH_TOP_K == 10
    assert MIN_SEARCH_TOP_K == 1
    assert MAX_SEARCH_TOP_K == 20
    assert MAX_DELEGATED_REQUEST_CHARS == 140
    assert EligibilityStatus.INSUFFICIENT_INFORMATION.value == "insufficient_information"
    assert ConsentDecision.REVOKED.value == "revoked"


def test_portal_models_and_constraints() -> None:
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES

    # user_sessions stores hashes only, never raw tokens.
    user_sessions = Base.metadata.tables["user_sessions"]
    assert "token_hash" in user_sessions.c
    assert "csrf_token_hash" in user_sessions.c
    assert "token" not in user_sessions.c
    assert "csrf_token" not in user_sessions.c
    assert any(
        isinstance(c, UniqueConstraint) and list(c.columns.keys()) == ["token_hash"]
        for c in user_sessions.constraints
    ) or user_sessions.c["token_hash"].unique

    # saved_scholarships snapshot columns and unique key.
    saved = Base.metadata.tables["saved_scholarships"]
    for col in (
        "coverage",
        "financial_benefits_snapshot",
        "application_deadline",
        "deadline_status",
        "official_scheme_url",
        "scheme_verification_status",
    ):
        assert col in saved.c
    assert any(
        isinstance(c, UniqueConstraint)
        and [col.name for col in c.columns] == ["user_id", "source_network_origin", "scheme_code"]
        for c in saved.constraints
    )

    # consent_records: approved_fields removed; append-only parent ON DELETE RESTRICT & partial unique index.
    consent = Base.metadata.tables["consent_records"]
    assert "approved_fields" not in consent.c
    parent_fks = [fk for fk in consent.foreign_keys if fk.parent.name == "parent_consent_id"]
    assert len(parent_fks) == 1
    assert parent_fks[0].ondelete == "RESTRICT"

    check_sqls = [str(c.sqltext) for c in consent.constraints if isinstance(c, CheckConstraint)]
    assert not any("approved_fields" in s for s in check_sqls)
    assert any("revoked_at IS NOT NULL AND parent_consent_id IS NOT NULL" in s for s in check_sqls)
    assert any("revoked_at IS NULL AND parent_consent_id IS NULL" in s for s in check_sqls)

    partial_idx = [
        idx
        for idx in consent.indexes
        if isinstance(idx, Index) and idx.name == "uq_consent_records_single_revocation_per_parent"
    ]
    assert len(partial_idx) == 1
    assert partial_idx[0].unique is True


def test_alembic_configuration_and_migration_discovery() -> None:
    backend_root = Path(__file__).resolve().parents[1]
    assert (backend_root / "alembic.ini").is_file()
    versions_dir = backend_root / "app" / "db" / "migrations" / "versions"
    migration_files = sorted(versions_dir.glob("*.py"))
    assert [f.name for f in migration_files] == [
        "0001_initial_portal_schema.py",
        "0002_consent_record_integrity.py",
    ]

    for migration_file in migration_files:
        source = migration_file.read_text(encoding="utf-8")
        tree = ast.parse(source)
        func_names = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
        assert {"upgrade", "downgrade"}.issubset(func_names)

    m1_source = migration_files[0].read_text(encoding="utf-8")
    assert 'revision: str = "0001_initial_portal_schema"' in m1_source
    assert "down_revision: str | None = None" in m1_source
    assert 'ondelete="RESTRICT"' in m1_source
    assert "CREATE EXTENSION IF NOT EXISTS citext" in m1_source

    m2_source = migration_files[1].read_text(encoding="utf-8")
    assert 'revision: str = "0002_consent_record_integrity"' in m2_source
    assert 'down_revision: str | None = "0001_initial_portal_schema"' in m2_source
