"""Initial civicbridge_portal_db schema (Phase A, ACP v1.0).

Revision ID: 0001_initial_portal_schema
Revises: None
Create Date: 2026-12-22
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_portal_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", postgresql.CITEXT(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("preferred_language", sa.Text(), nullable=False, server_default=sa.text("'en'")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("preferred_language IN ('en','gu','hi')", name="ck_users_preferred_language_valid"),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    op.create_table(
        "user_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("csrf_token_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("user_agent_summary", sa.Text(), nullable=True),
        sa.CheckConstraint("expires_at > created_at", name="ck_user_sessions_expires_after_created"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_user_sessions_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_user_sessions"),
        sa.UniqueConstraint("token_hash", name="uq_user_sessions_token_hash"),
    )
    op.create_index("ix_user_sessions_user_id_revoked_at", "user_sessions", ["user_id", "revoked_at"])
    op.create_index("ix_user_sessions_expires_at", "user_sessions", ["expires_at"])

    op.create_table(
        "student_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("study_state", sa.Text(), nullable=True),
        sa.Column("study_district", sa.Text(), nullable=True),
        sa.Column("education_level", sa.Text(), nullable=True),
        sa.Column("course_name", sa.Text(), nullable=True),
        sa.Column("institution_type", sa.Text(), nullable=True),
        sa.Column("academic_percentage", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("current_year_of_study", sa.SmallInteger(), nullable=True),
        sa.Column("annual_family_income", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("income_band", sa.Text(), nullable=True),
        sa.Column("reservation_category", sa.Text(), nullable=True),
        sa.Column("gender", sa.Text(), nullable=True),
        sa.Column("has_disability", sa.Boolean(), nullable=True),
        sa.Column("domicile_state", sa.Text(), nullable=True),
        sa.Column("is_minority", sa.Boolean(), nullable=True),
        sa.Column(
            "extra_scheme_attributes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "education_level IS NULL OR education_level IN ('ug','pg')",
            name="ck_student_profiles_education_level_valid",
        ),
        sa.CheckConstraint(
            "institution_type IS NULL OR institution_type IN "
            "('government','grant_in_aid','self_financed','private','central','unknown')",
            name="ck_student_profiles_institution_type_valid",
        ),
        sa.CheckConstraint(
            "academic_percentage IS NULL OR academic_percentage BETWEEN 0 AND 100",
            name="ck_student_profiles_academic_percentage_range",
        ),
        sa.CheckConstraint(
            "current_year_of_study IS NULL OR current_year_of_study BETWEEN 1 AND 6",
            name="ck_student_profiles_current_year_range",
        ),
        sa.CheckConstraint(
            "annual_family_income IS NULL OR annual_family_income >= 0",
            name="ck_student_profiles_annual_family_income_non_negative",
        ),
        sa.CheckConstraint(
            "income_band IS NULL OR income_band IN "
            "('below_1_lakh','1_to_2_lakh','2_to_3_lakh','3_to_6_lakh',"
            "'6_to_8_lakh','8_to_10_lakh','above_10_lakh')",
            name="ck_student_profiles_income_band_valid",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(extra_scheme_attributes) = 'object'",
            name="ck_student_profiles_extra_attrs_is_object",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_student_profiles_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_student_profiles"),
        sa.UniqueConstraint("user_id", name="uq_student_profiles_user_id"),
    )

    op.create_table(
        "saved_scholarships",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scheme_code", sa.Text(), nullable=False),
        sa.Column("source_network_origin", sa.Text(), nullable=False),
        sa.Column("scheme_name", sa.Text(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("coverage", sa.Text(), nullable=True),
        sa.Column(
            "financial_benefits_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("last_eligibility_status", sa.Text(), nullable=True),
        sa.Column("application_deadline", sa.Date(), nullable=True),
        sa.Column("deadline_status", sa.Text(), nullable=False, server_default=sa.text("'not_published'")),
        sa.Column("official_scheme_url", sa.Text(), nullable=True),
        sa.Column("official_application_url", sa.Text(), nullable=True),
        sa.Column("scheme_verification_status", sa.Text(), nullable=True),
        sa.Column("source_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "coverage IS NULL OR coverage IN ('gujarat_state','central')",
            name="ck_saved_scholarships_coverage_valid",
        ),
        sa.CheckConstraint(
            "last_eligibility_status IS NULL OR last_eligibility_status IN "
            "('potentially_eligible','not_eligible','insufficient_information')",
            name="ck_saved_scholarships_last_eligibility_status_valid",
        ),
        sa.CheckConstraint(
            "deadline_status IN ('published','not_published','closed','rolling','needs_reverification')",
            name="ck_saved_scholarships_deadline_status_valid",
        ),
        sa.CheckConstraint(
            "(deadline_status = 'published' AND application_deadline IS NOT NULL) "
            "OR (deadline_status = 'not_published' AND application_deadline IS NULL) "
            "OR deadline_status IN ('closed','rolling','needs_reverification')",
            name="ck_saved_scholarships_deadline_consistency",
        ),
        sa.CheckConstraint(
            "official_scheme_url IS NULL OR official_scheme_url ~ '^https://'",
            name="ck_saved_scholarships_official_scheme_url_https",
        ),
        sa.CheckConstraint(
            "official_application_url IS NULL OR official_application_url ~ '^https://'",
            name="ck_saved_scholarships_official_application_url_https",
        ),
        sa.CheckConstraint(
            "scheme_verification_status IS NULL OR scheme_verification_status IN "
            "('verified','draft','stale','archived')",
            name="ck_saved_scholarships_verification_status_valid",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(financial_benefits_snapshot) = 'object'",
            name="ck_saved_scholarships_financial_benefits_snapshot_object",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_saved_scholarships_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_saved_scholarships"),
        sa.UniqueConstraint("user_id", "source_network_origin", "scheme_code", name="uq_saved_scholarships_user_origin_scheme"),
    )
    op.create_index("ix_saved_scholarships_user_saved_at", "saved_scholarships", ["user_id", sa.text("saved_at DESC")])
    op.create_index(
        "ix_saved_scholarships_user_deadline",
        "saved_scholarships",
        ["user_id", "application_deadline"],
        postgresql_where=sa.text("application_deadline IS NOT NULL"),
    )

    op.create_table(
        "saved_scholarship_checklist_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("saved_scholarship_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_code", sa.Text(), nullable=False),
        sa.Column("document_name", sa.Text(), nullable=False),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("is_checked", sa.Boolean(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("official_instruction_ref", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "official_instruction_ref IS NULL OR official_instruction_ref ~ '^https://'",
            name="ck_saved_scholarship_checklist_items_official_instruction_ref_https",
        ),
        sa.ForeignKeyConstraint(
            ["saved_scholarship_id"],
            ["saved_scholarships.id"],
            name="fk_saved_checklist_saved_scholarship_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_saved_scholarship_checklist_items"),
        sa.UniqueConstraint("saved_scholarship_id", "document_code", name="uq_saved_checklist_saved_doc_code"),
    )
    op.create_index("ix_saved_checklist_saved_scholarship_id", "saved_scholarship_checklist_items", ["saved_scholarship_id"])

    op.create_table(
        "consent_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("parent_consent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("session_hash", sa.Text(), nullable=False),
        sa.Column("request_correlation_id", sa.Text(), nullable=False),
        sa.Column("destination_origin", sa.Text(), nullable=False),
        sa.Column("destination_network", sa.Text(), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column(
            "approved_fields",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("decision", sa.Text(), nullable=False),
        sa.Column("scope", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("decision IN ('approved','declined','revoked')", name="ck_consent_records_decision_valid"),
        sa.CheckConstraint("scope IN ('single_request','session_origin')", name="ck_consent_records_scope_valid"),
        sa.CheckConstraint("jsonb_typeof(approved_fields) = 'array'", name="ck_consent_records_approved_fields_array"),
        sa.CheckConstraint(
            "decision != 'revoked' OR (revoked_at IS NOT NULL AND parent_consent_id IS NOT NULL)",
            name="ck_consent_records_revoked_requires_parent_and_timestamp",
        ),
        sa.CheckConstraint(
            "decision = 'revoked' OR (revoked_at IS NULL AND parent_consent_id IS NULL)",
            name="ck_consent_records_non_revoked_forbids_parent_and_timestamp",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_consent_records_user_id_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["parent_consent_id"],
            ["consent_records.id"],
            name="fk_consent_records_parent_consent_id_consent_records",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_consent_records"),
    )
    op.create_index("ix_consent_records_session_created", "consent_records", ["session_hash", sa.text("created_at DESC")])
    op.create_index("ix_consent_records_user_created", "consent_records", ["user_id", sa.text("created_at DESC")])
    op.create_index(
        "uq_consent_records_single_revocation_per_parent",
        "consent_records",
        ["parent_consent_id"],
        unique=True,
        postgresql_where=sa.text("decision = 'revoked' AND parent_consent_id IS NOT NULL"),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("resource_type", sa.Text(), nullable=True),
        sa.Column("resource_id", sa.Text(), nullable=True),
        sa.Column("request_id", sa.Text(), nullable=False),
        sa.Column(
            "metadata_redacted",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("jsonb_typeof(metadata_redacted) = 'object'", name="ck_audit_logs_metadata_redacted_object"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_audit_logs_user_id_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_audit_logs"),
    )
    op.create_index("ix_audit_logs_created_at_desc", "audit_logs", [sa.text("created_at DESC")])
    op.create_index("ix_audit_logs_request_id", "audit_logs", ["request_id"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("consent_records")
    op.drop_table("saved_scholarship_checklist_items")
    op.drop_table("saved_scholarships")
    op.drop_table("student_profiles")
    op.drop_table("user_sessions")
    op.drop_table("users")
