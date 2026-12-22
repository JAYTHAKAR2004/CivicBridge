"""Remove consent_records.approved_fields and enforce DB-level revocation integrity.

Revision ID: 0002_consent_record_integrity
Revises: 0001_initial_portal_schema
Create Date: 2026-12-22

Transactionality:
  Alembic env.py wraps every migration inside `context.begin_transaction()`, and
  all DDL below (`ALTER TABLE`, `CREATE/DROP FUNCTION`, `CREATE/DROP TRIGGER`)
  is transactional in PostgreSQL. If any constraint fails against existing rows,
  the entire migration rolls back atomically.

Downgrade / data-loss implication:
  `upgrade()` irreversibly drops `consent_records.approved_fields`.
  `downgrade()` removes the consent triggers, restores the original 0001 CHECK
  constraint names, and re-adds `approved_fields` as `JSONB NOT NULL DEFAULT
  '[]'::jsonb`, so any pre-upgrade values in `approved_fields` cannot be
  recovered automatically (archive/dump before upgrading non-empty databases).
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_consent_record_integrity"
down_revision: str | None = "0001_initial_portal_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Exact CHECK constraint names produced by 0001_initial_portal_schema under
# Base.metadata NAMING_CONVENTION (verified live against PostgreSQL 16).
_OLD_0001_CHECK_CONSTRAINTS: tuple[str, ...] = (
    "ck_consent_records_ck_consent_records_approved_fields_array",
    "ck_consent_records_ck_consent_records_decision_valid",
    "ck_consent_records_ck_consent_records_scope_valid",
    "ck_consent_records_ck_consent_records_revoked_requires__bc2e",
    "ck_consent_records_ck_consent_records_non_revoked_forbi_2872",
)


def upgrade() -> None:
    # 1. Remove 0001's double-prefixed CHECK constraints (including approved_fields_array).
    for constraint_name in _OLD_0001_CHECK_CONSTRAINTS:
        op.execute(f"ALTER TABLE consent_records DROP CONSTRAINT IF EXISTS {constraint_name}")

    # 2. Drop deprecated approved_fields column (no replacement column).
    op.drop_column("consent_records", "approved_fields")

    # 3. Install canonical CHECK constraints matching ConsentRecord.__table__.
    #    Using explicit SQL avoids double-prefixing under Base.metadata NAMING_CONVENTION.
    op.execute(
        "ALTER TABLE consent_records ADD CONSTRAINT ck_consent_records_decision_valid "
        "CHECK (decision IN ('approved','declined','revoked'))"
    )
    op.execute(
        "ALTER TABLE consent_records ADD CONSTRAINT ck_consent_records_scope_valid "
        "CHECK (scope IN ('single_request','session_origin'))"
    )
    op.execute(
        "ALTER TABLE consent_records ADD CONSTRAINT ck_consent_records_revoked_requires_parent_and_timestamp "
        "CHECK (decision != 'revoked' OR (revoked_at IS NOT NULL AND parent_consent_id IS NOT NULL))"
    )
    op.execute(
        "ALTER TABLE consent_records ADD CONSTRAINT ck_consent_records_non_revoked_forbids_parent_and_timestamp "
        "CHECK (decision = 'revoked' OR (revoked_at IS NULL AND parent_consent_id IS NULL))"
    )

    # 4. Cross-row revocation integrity trigger (BEFORE INSERT):
    #    - CHECK cannot inspect the parent row.
    #    - A MATCH SIMPLE composite FK skips validation when user_id IS NULL (guest users)
    #      and cannot require parent.decision = 'approved' without redundant columns.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION consent_records_validate_revocation()
        RETURNS trigger AS $$
        DECLARE
            parent_row record;
            parent_row_count integer;
        BEGIN
            IF NEW.decision <> 'revoked' THEN
                RETURN NEW;
            END IF;

            IF NEW.parent_consent_id IS NULL THEN
                RAISE EXCEPTION 'revoked consent record requires non-null parent_consent_id'
                    USING ERRCODE = '23514';
            END IF;

            IF NEW.revoked_at IS NULL THEN
                RAISE EXCEPTION 'revoked consent record requires non-null revoked_at'
                    USING ERRCODE = '23514';
            END IF;

            IF NEW.parent_consent_id = NEW.id THEN
                RAISE EXCEPTION 'consent record cannot revoke itself'
                    USING ERRCODE = '23514';
            END IF;

            EXECUTE format(
                'SELECT id, decision, session_hash, destination_origin, destination_network, user_id '
                'FROM %I.consent_records WHERE id = $1 FOR SHARE',
                TG_TABLE_SCHEMA
            )
            INTO parent_row
            USING NEW.parent_consent_id;

            GET DIAGNOSTICS parent_row_count = ROW_COUNT;
            IF parent_row_count = 0 THEN
                RAISE EXCEPTION 'parent consent record % does not exist', NEW.parent_consent_id
                    USING ERRCODE = '23503';
            END IF;

            IF parent_row.decision <> 'approved' THEN
                RAISE EXCEPTION 'revocation must reference an approved parent consent record (found %)',
                    parent_row.decision
                    USING ERRCODE = '23514';
            END IF;

            IF NEW.session_hash IS DISTINCT FROM parent_row.session_hash THEN
                RAISE EXCEPTION 'revocation session_hash does not match parent consent record'
                    USING ERRCODE = '23514';
            END IF;

            IF NEW.destination_origin IS DISTINCT FROM parent_row.destination_origin THEN
                RAISE EXCEPTION 'revocation destination_origin does not match parent consent record'
                    USING ERRCODE = '23514';
            END IF;

            IF NEW.destination_network IS DISTINCT FROM parent_row.destination_network THEN
                RAISE EXCEPTION 'revocation destination_network does not match parent consent record'
                    USING ERRCODE = '23514';
            END IF;

            IF NEW.user_id IS DISTINCT FROM parent_row.user_id THEN
                RAISE EXCEPTION 'revocation user_id does not match parent consent record'
                    USING ERRCODE = '23514';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_consent_records_validate_revocation
        BEFORE INSERT ON consent_records
        FOR EACH ROW
        EXECUTE FUNCTION consent_records_validate_revocation();
        """
    )

    # 5. Append-only enforcement trigger (BEFORE UPDATE OR DELETE):
    #    - Blocks DELETE of any consent row (defense in depth alongside FK ON DELETE RESTRICT).
    #    - Blocks UPDATE of all columns EXCEPT system-initiated FK ON DELETE SET NULL anonymization
    #      when an owning row in users is deleted (pg_trigger_depth() > 1 and old user no longer exists).
    op.execute(
        """
        CREATE OR REPLACE FUNCTION consent_records_enforce_append_only()
        RETURNS trigger AS $$
        DECLARE
            parent_user_exists boolean;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'consent_records is append-only; DELETE is prohibited'
                    USING ERRCODE = '23514';
            END IF;

            IF TG_OP = 'UPDATE' THEN
                IF OLD.user_id IS NOT NULL
                   AND NEW.user_id IS NULL
                   AND pg_trigger_depth() > 1
                   AND OLD.id = NEW.id
                   AND OLD.parent_consent_id IS NOT DISTINCT FROM NEW.parent_consent_id
                   AND OLD.session_hash = NEW.session_hash
                   AND OLD.request_correlation_id = NEW.request_correlation_id
                   AND OLD.destination_origin = NEW.destination_origin
                   AND OLD.destination_network = NEW.destination_network
                   AND OLD.purpose = NEW.purpose
                   AND OLD.decision = NEW.decision
                   AND OLD.scope = NEW.scope
                   AND OLD.expires_at IS NOT DISTINCT FROM NEW.expires_at
                   AND OLD.revoked_at IS NOT DISTINCT FROM NEW.revoked_at
                   AND OLD.created_at = NEW.created_at
                THEN
                    EXECUTE format(
                        'SELECT EXISTS (SELECT 1 FROM %I.users WHERE id = $1)',
                        TG_TABLE_SCHEMA
                    )
                    INTO parent_user_exists
                    USING OLD.user_id;

                    IF NOT parent_user_exists THEN
                        RETURN NEW;
                    END IF;
                END IF;

                RAISE EXCEPTION
                    'consent_records is append-only; UPDATE is prohibited except FK user_id anonymization on user deletion'
                    USING ERRCODE = '23514';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_consent_records_append_only
        BEFORE UPDATE OR DELETE ON consent_records
        FOR EACH ROW
        EXECUTE FUNCTION consent_records_enforce_append_only();
        """
    )


def downgrade() -> None:
    # 1. Remove consent triggers before their backing functions.
    op.execute("DROP TRIGGER IF EXISTS trg_consent_records_append_only ON consent_records")
    op.execute("DROP FUNCTION IF EXISTS consent_records_enforce_append_only()")
    op.execute("DROP TRIGGER IF EXISTS trg_consent_records_validate_revocation ON consent_records")
    op.execute("DROP FUNCTION IF EXISTS consent_records_validate_revocation()")

    # 2. Remove canonical CHECK constraints installed by this migration.
    op.execute("ALTER TABLE consent_records DROP CONSTRAINT IF EXISTS ck_consent_records_decision_valid")
    op.execute("ALTER TABLE consent_records DROP CONSTRAINT IF EXISTS ck_consent_records_scope_valid")
    op.execute(
        "ALTER TABLE consent_records DROP CONSTRAINT IF EXISTS ck_consent_records_revoked_requires_parent_and_timestamp"
    )
    op.execute(
        "ALTER TABLE consent_records DROP CONSTRAINT IF EXISTS ck_consent_records_non_revoked_forbids_parent_and_timestamp"
    )

    # 3. Restore approved_fields column with empty-array default.
    #    DATA-LOSS NOTE: previously dropped values are NOT recoverable.
    op.add_column(
        "consent_records",
        sa.Column(
            "approved_fields",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )

    # 4. Restore original 0001 CHECK constraint names verbatim.
    op.execute(
        "ALTER TABLE consent_records ADD CONSTRAINT ck_consent_records_ck_consent_records_approved_fields_array "
        "CHECK (jsonb_typeof(approved_fields) = 'array')"
    )
    op.execute(
        "ALTER TABLE consent_records ADD CONSTRAINT ck_consent_records_ck_consent_records_decision_valid "
        "CHECK (decision IN ('approved','declined','revoked'))"
    )
    op.execute(
        "ALTER TABLE consent_records ADD CONSTRAINT ck_consent_records_ck_consent_records_scope_valid "
        "CHECK (scope IN ('single_request','session_origin'))"
    )
    op.execute(
        "ALTER TABLE consent_records ADD CONSTRAINT ck_consent_records_ck_consent_records_revoked_requires__bc2e "
        "CHECK (decision != 'revoked' OR (revoked_at IS NOT NULL AND parent_consent_id IS NOT NULL))"
    )
    op.execute(
        "ALTER TABLE consent_records ADD CONSTRAINT ck_consent_records_ck_consent_records_non_revoked_forbi_2872 "
        "CHECK (decision = 'revoked' OR (revoked_at IS NULL AND parent_consent_id IS NULL))"
    )
