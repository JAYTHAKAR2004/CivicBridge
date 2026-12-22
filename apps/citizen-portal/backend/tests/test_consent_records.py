"""Focused unit tests for ConsentRecord model and 0001 -> 0002 migration integrity."""

import ast
from pathlib import Path
import re

from sqlalchemy import CheckConstraint, Index
from sqlalchemy.dialects import postgresql

from app.db.base import Base
from app.models import portal as portal_models
from app.models.portal import ConsentRecord

VERSIONS_DIR = Path(__file__).resolve().parents[1] / "app" / "db" / "migrations" / "versions"
MIGRATION_0001 = VERSIONS_DIR / "0001_initial_portal_schema.py"
MIGRATION_0002 = VERSIONS_DIR / "0002_consent_record_integrity.py"

EXPECTED_FINAL_COLUMNS = {
    "id",
    "user_id",
    "parent_consent_id",
    "session_hash",
    "request_correlation_id",
    "destination_origin",
    "destination_network",
    "purpose",
    "decision",
    "scope",
    "expires_at",
    "revoked_at",
    "created_at",
}

EXPECTED_0001_OLD_CHECKS = (
    "ck_consent_records_ck_consent_records_approved_fields_array",
    "ck_consent_records_ck_consent_records_decision_valid",
    "ck_consent_records_ck_consent_records_scope_valid",
    "ck_consent_records_ck_consent_records_revoked_requires__bc2e",
    "ck_consent_records_ck_consent_records_non_revoked_forbi_2872",
)

EXPECTED_FINAL_CHECK_NAMES = {
    "ck_consent_records_decision_valid",
    "ck_consent_records_scope_valid",
    "ck_consent_records_revoked_requires_parent_and_timestamp",
    "ck_consent_records_non_revoked_forbids_parent_and_timestamp",
}


def _normalize_sql(sql: str) -> str:
    return re.sub(r"\s+", " ", sql).strip()


def _extract_revision_meta(path: Path) -> tuple[str | None, str | None]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    revision: str | None = None
    down_revision: str | None = None
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id == "revision" and isinstance(node.value, ast.Constant):
                revision = node.value.value
            elif node.target.id == "down_revision" and isinstance(node.value, ast.Constant):
                down_revision = node.value.value
    return revision, down_revision


def _extract_0001_consent_columns(source: str) -> set[str]:
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "create_table"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and node.args[0].value == "consent_records"
        ):
            cols: set[str] = set()
            for arg in node.args[1:]:
                if (
                    isinstance(arg, ast.Call)
                    and isinstance(arg.func, ast.Attribute)
                    and arg.func.attr == "Column"
                    and arg.args
                    and isinstance(arg.args[0], ast.Constant)
                    and isinstance(arg.args[0].value, str)
                ):
                    cols.add(arg.args[0].value)
            return cols
    raise AssertionError("consent_records create_table call not found in 0001 migration")


def test_migration_chain_ordering() -> None:
    files = sorted(VERSIONS_DIR.glob("*.py"))
    assert [f.name for f in files] == [
        "0001_initial_portal_schema.py",
        "0002_consent_record_integrity.py",
    ]
    assert _extract_revision_meta(MIGRATION_0001) == ("0001_initial_portal_schema", None)
    assert _extract_revision_meta(MIGRATION_0002) == (
        "0002_consent_record_integrity",
        "0001_initial_portal_schema",
    )


def test_0001_restored_to_original_applied_schema() -> None:
    source = MIGRATION_0001.read_text(encoding="utf-8")
    cols_0001 = _extract_0001_consent_columns(source)
    assert cols_0001 == EXPECTED_FINAL_COLUMNS | {"approved_fields"}
    assert "ck_consent_records_approved_fields_array" in source
    assert "trg_consent_records_validate_revocation" not in source
    assert "trg_consent_records_append_only" not in source


def test_model_excludes_approved_fields_and_preserves_constraints() -> None:
    table = Base.metadata.tables["consent_records"]
    model_cols = set(table.c.keys())
    assert model_cols == EXPECTED_FINAL_COLUMNS
    assert "approved_fields" not in model_cols

    check_names = {c.name for c in table.constraints if isinstance(c, CheckConstraint)}
    assert check_names == EXPECTED_FINAL_CHECK_NAMES

    # Parent FK preserves ON DELETE RESTRICT.
    parent_fks = [fk for fk in table.foreign_keys if fk.parent.name == "parent_consent_id"]
    assert len(parent_fks) == 1
    assert parent_fks[0].ondelete == "RESTRICT"
    assert parent_fks[0].target_fullname == "consent_records.id"

    # Nullable guest user FK uses ON DELETE SET NULL.
    user_fks = [fk for fk in table.foreign_keys if fk.parent.name == "user_id"]
    assert len(user_fks) == 1
    assert user_fks[0].ondelete == "SET NULL"
    assert table.c["user_id"].nullable is True

    # Partial unique index allows at most one revocation per parent consent.
    partial_indexes = [
        idx
        for idx in table.indexes
        if isinstance(idx, Index) and idx.name == "uq_consent_records_single_revocation_per_parent"
    ]
    assert len(partial_indexes) == 1
    idx = partial_indexes[0]
    assert idx.unique is True
    assert [col.name for col in idx.columns] == ["parent_consent_id"]
    compiled_where = str(
        idx.dialect_options["postgresql"]["where"].compile(dialect=postgresql.dialect())
    )
    assert "decision = 'revoked' AND parent_consent_id IS NOT NULL" in compiled_where


def test_0002_upgrade_matches_model_and_triggers() -> None:
    source = MIGRATION_0002.read_text(encoding="utf-8")
    upgrade_part, downgrade_part = source.split("def downgrade() -> None:")
    normalized_upgrade = _normalize_sql(upgrade_part)

    # Drops all exact 0001 double-prefixed CHECK constraints and approved_fields column.
    for old_ck in EXPECTED_0001_OLD_CHECKS:
        assert old_ck in upgrade_part
    assert 'op.drop_column("consent_records", "approved_fields")' in upgrade_part

    # Adds all canonical CHECK constraints matching Base.metadata.
    for canonical_ck in EXPECTED_FINAL_CHECK_NAMES:
        assert f"ADD CONSTRAINT {canonical_ck}" in upgrade_part

    # Exact trigger DDL parity between ConsentRecord model and 0002 migration.
    for ddl in (
        portal_models._CONSENT_VALIDATE_REVOCATION_FUNCTION_DDL,
        portal_models._CONSENT_VALIDATE_REVOCATION_TRIGGER_DDL,
        portal_models._CONSENT_APPEND_ONLY_FUNCTION_DDL,
        portal_models._CONSENT_APPEND_ONLY_TRIGGER_DDL,
    ):
        assert _normalize_sql(ddl.statement) in normalized_upgrade

    # Key safety invariants present in trigger SQL.
    validate_sql = portal_models._CONSENT_VALIDATE_REVOCATION_FUNCTION_DDL.statement
    assert "FOR SHARE" in validate_sql
    assert "GET DIAGNOSTICS parent_row_count = ROW_COUNT" in validate_sql
    assert "IF NOT FOUND" not in validate_sql  # EXECUTE does not set FOUND in PL/pgSQL.
    assert "parent_row.decision <> 'approved'" in validate_sql
    assert "NEW.session_hash IS DISTINCT FROM parent_row.session_hash" in validate_sql
    assert "NEW.destination_origin IS DISTINCT FROM parent_row.destination_origin" in validate_sql
    assert "NEW.destination_network IS DISTINCT FROM parent_row.destination_network" in validate_sql
    assert "NEW.user_id IS DISTINCT FROM parent_row.user_id" in validate_sql
    assert "NEW.parent_consent_id = NEW.id" in validate_sql
    assert "ERRCODE = '23503'" in validate_sql

    append_sql = portal_models._CONSENT_APPEND_ONLY_FUNCTION_DDL.statement
    assert "TG_OP = 'DELETE'" in append_sql
    assert "TG_OP = 'UPDATE'" in append_sql
    assert "pg_trigger_depth() > 1" in append_sql
    assert "OLD.user_id IS NOT NULL" in append_sql
    assert "NEW.user_id IS NULL" in append_sql
    assert "NOT parent_user_exists" in append_sql

    # Downgrade drops triggers before functions, drops new CHECKs, restores column and old CHECKs.
    drop_tr_append = downgrade_part.index("DROP TRIGGER IF EXISTS trg_consent_records_append_only")
    drop_fn_append = downgrade_part.index("DROP FUNCTION IF EXISTS consent_records_enforce_append_only()")
    drop_tr_val = downgrade_part.index("DROP TRIGGER IF EXISTS trg_consent_records_validate_revocation")
    drop_fn_val = downgrade_part.index("DROP FUNCTION IF EXISTS consent_records_validate_revocation()")
    add_col = downgrade_part.index('op.add_column(')
    assert drop_tr_append < drop_fn_append < add_col
    assert drop_tr_val < drop_fn_val < add_col
    for canonical_ck in EXPECTED_FINAL_CHECK_NAMES:
        assert f"DROP CONSTRAINT IF EXISTS {canonical_ck}" in downgrade_part
    for old_ck in EXPECTED_0001_OLD_CHECKS:
        assert f"ADD CONSTRAINT {old_ck}" in downgrade_part
