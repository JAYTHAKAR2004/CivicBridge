"""Phase A foundation tests for Scholarship Services backend."""

import ast
import json
import logging
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint

import app.models  # noqa: F401
from app.core.config import Settings
from app.core.logging import REDACTED, JsonLogFormatter, redact_value
from app.db.base import Base
from app.main import create_app
from shared.common.enums import ConditionType, Coverage, RuleOperator
from shared.schemas.common import ErrorEnvelope, HealthResponse, ReadinessResponse

EXPECTED_TABLES = {
    "scholarship_sources",
    "scholarship_schemes",
    "eligibility_rule_groups",
    "eligibility_rules",
    "scholarship_documents",
    "scholarship_chunks",
    "scholarship_embeddings",
    "scholarship_service_audit_logs",
    "assistant_conversations",
    "assistant_messages",
}


def test_app_startup_and_liveness() -> None:
    app = create_app()
    client = TestClient(app)

    for path in ("/health", "/api/v1/health/live"):
        response = client.get(path)
        assert response.status_code == 200
        body = HealthResponse.model_validate(response.json())
        assert body.status == "ok"
        assert body.service == "scholarship-services-backend"
        assert response.headers["X-Request-ID"].startswith("req_")
        assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_readiness_ok_when_db_and_pgvector_ready() -> None:
    client = TestClient(create_app())
    checks = {"database": "ok", "pgvector": "ok", "pg_trgm": "ok"}
    with patch("app.services.health_service.check_database_ready", new=AsyncMock(return_value=(True, checks))):
        for path in ("/ready", "/api/v1/health/ready"):
            response = client.get(path)
            assert response.status_code == 200
            body = ReadinessResponse.model_validate(response.json())
            assert body.status == "ready"
            assert body.checks == checks


def test_readiness_503_when_pgvector_missing() -> None:
    client = TestClient(create_app())
    checks = {"database": "ok", "pgvector": "missing_extension", "pg_trgm": "optional_missing"}
    with patch("app.services.health_service.check_database_ready", new=AsyncMock(return_value=(False, checks))):
        response = client.get("/ready")
        assert response.status_code == 503
        body = ReadinessResponse.model_validate(response.json())
        assert body.status == "degraded"
        assert body.checks["pgvector"] == "missing_extension"


def test_not_found_uses_error_envelope() -> None:
    client = TestClient(create_app())
    response = client.get("/api/v1/nonexistent")
    assert response.status_code == 404
    envelope = ErrorEnvelope.model_validate(response.json())
    assert envelope.error.code == "NOT_FOUND"
    assert envelope.error.request_id


def test_settings_validation() -> None:
    valid = Settings(
        scholarships_database_url="postgresql+asyncpg://u:p@127.0.0.1:5433/civicbridge_scholarships_db",
        scholarships_public_url="https://scholarships.example/",
        scholarships_mcp_allowed_origins="https://portal.example, https://scholarships.example",
    )
    assert valid.scholarships_public_url == "https://scholarships.example"
    assert valid.mcp_allowed_origins_list == ["https://portal.example", "https://scholarships.example"]

    with pytest.raises(ValidationError):
        Settings(scholarships_database_url="sqlite://")

    with pytest.raises(ValidationError):
        Settings(scholarships_public_url="ftp://scholarships.example")


def test_log_redaction() -> None:
    redacted = redact_value(
        {
            "authorization": "Bearer secret-token",
            "embedding_api_key": "sk-1234567890abcdef1234",
            "safe": "gj_mysy_ug",
        }
    )
    assert redacted["authorization"] == REDACTED
    assert redacted["embedding_api_key"] == REDACTED
    assert redacted["safe"] == "gj_mysy_ug"


def test_json_log_formatter_suppresses_exception_details_in_production() -> None:
    secret = "sk-supersecret1234567890abcdef"
    try:
        raise RuntimeError(f"internal failure {secret}")
    except RuntimeError:
        record = logging.LogRecord(
            name="app.test",
            level=logging.ERROR,
            pathname=__file__,
            lineno=1,
            msg="Request failed",
            args=(),
            exc_info=sys.exc_info(),
        )

    prod_output = JsonLogFormatter(service_name="scholarship-services-backend", env="production").format(record)
    prod_parsed = json.loads(prod_output)
    assert prod_parsed["exception_type"] == "RuntimeError"
    assert "exception" not in prod_parsed
    assert secret not in prod_output
    assert "internal failure" not in prod_output

    dev_output = JsonLogFormatter(service_name="scholarship-services-backend", env="development").format(record)
    dev_parsed = json.loads(dev_output)
    assert "exception" in dev_parsed
    assert REDACTED in dev_parsed["exception"]
    assert secret not in dev_output


def test_shared_enums_importable() -> None:
    assert Coverage.GUJARAT_STATE.value == "gujarat_state"
    assert ConditionType.ALL_OF.value == "all_of"
    assert RuleOperator.BETWEEN.value == "between"


def test_scholarships_models_and_constraints() -> None:
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES
    assert "scholarship_embeddings" in Base.metadata.tables
    embeddings = Base.metadata.tables["scholarship_embeddings"]
    emb_checks = [str(c.sqltext) for c in embeddings.constraints if isinstance(c, CheckConstraint)]
    assert any("embedding_dim = 768" in s for s in emb_checks)

    # scholarship_schemes uses cardinality(...) >= 1 and localized key CHECKs.
    schemes = Base.metadata.tables["scholarship_schemes"]
    scheme_checks = [str(c.sqltext) for c in schemes.constraints if isinstance(c, CheckConstraint)]
    assert any("cardinality(categories) >= 1" in s for s in scheme_checks)
    assert any("cardinality(education_levels) >= 1" in s for s in scheme_checks)
    assert any("localized_names - ARRAY['en','gu','hi']" in s for s in scheme_checks)
    assert "application_steps" in schemes.c

    # eligibility_rule_groups has UNIQUE (id, scheme_id).
    groups = Base.metadata.tables["eligibility_rule_groups"]
    assert any(
        isinstance(c, UniqueConstraint) and [col.name for col in c.columns] == ["id", "scheme_id"]
        for c in groups.constraints
    )

    # eligibility_rules uses composite FK (rule_group_id, scheme_id) and drops duplicate columns.
    rules = Base.metadata.tables["eligibility_rules"]
    assert "rule_group" not in rules.c
    assert "condition_type" not in rules.c
    composite_fks = [
        c
        for c in rules.constraints
        if isinstance(c, ForeignKeyConstraint)
        and [col.name for col in c.columns] == ["rule_group_id", "scheme_id"]
    ]
    assert len(composite_fks) == 1
    assert composite_fks[0].ondelete == "CASCADE"
    assert [el.target_fullname for el in composite_fks[0].elements] == [
        "eligibility_rule_groups.id",
        "eligibility_rule_groups.scheme_id",
    ]


def test_alembic_configuration_and_migration_discovery() -> None:
    backend_root = Path(__file__).resolve().parents[1]
    assert (backend_root / "alembic.ini").is_file()
    versions_dir = backend_root / "app" / "db" / "migrations" / "versions"
    migration_files = sorted(versions_dir.glob("*.py"))
    assert len(migration_files) == 3

    source = migration_files[0].read_text(encoding="utf-8")
    tree = ast.parse(source)
    func_names = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    assert {"upgrade", "downgrade"}.issubset(func_names)
    assert 'revision: str = "0001_initial_scholarships_schema"' in source
    assert "scholarship_embeddings" in source  # mentioned in docstring as intentionally omitted
    assert 'op.create_table(\n        "scholarship_embeddings"' not in source
    assert "CREATE EXTENSION IF NOT EXISTS vector" in source
    assert "to_tsvector('english'" in source
    assert "to_tsvector('simple'" in source
    assert "fk_eligibility_rules_group_scheme_composite" in source
    assert "cardinality(categories) >= 1" in source

    source_0002 = migration_files[1].read_text(encoding="utf-8")
    tree_0002 = ast.parse(source_0002)
    func_names_0002 = {node.name for node in tree_0002.body if isinstance(node, ast.FunctionDef)}
    assert {"upgrade", "downgrade"}.issubset(func_names_0002)
    assert 'revision: str = "0002_retrieval_embeddings"' in source_0002
    assert 'down_revision: str | None = "0001_initial_scholarships_schema"' in source_0002
    assert "EMBEDDING_DIMENSION = 768" in source_0002
    assert "vector_cosine_ops" in source_0002

    source_0003 = migration_files[2].read_text(encoding="utf-8")
    tree_0003 = ast.parse(source_0003)
    func_names_0003 = {node.name for node in tree_0003.body if isinstance(node, ast.FunctionDef)}
    assert {"upgrade", "downgrade"}.issubset(func_names_0003)
    assert 'revision: str = "0003_assistant_conversations"' in source_0003
    assert 'down_revision: str | None = "0002_retrieval_embeddings"' in source_0003
