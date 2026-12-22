"""Initial civicbridge_scholarships_db schema (Phase A, ACP v1.0).

`scholarship_embeddings` is intentionally omitted until the embedding model and
vector dimension are finalized.

Revision ID: 0001_initial_scholarships_schema
Revises: None
Create Date: 2026-12-22
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_scholarships_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    op.create_table(
        "scholarship_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("portal_name", sa.Text(), nullable=False),
        sa.Column("authority", sa.Text(), nullable=False),
        sa.Column("official_url", sa.Text(), nullable=False),
        sa.Column("source_type", sa.Text(), nullable=False),
        sa.Column("source_version", sa.Text(), nullable=True),
        sa.Column("published_date", sa.Date(), nullable=True),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("content_sha256", sa.Text(), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.CheckConstraint("official_url ~ '^https://'", name="ck_scholarship_sources_official_url_https"),
        sa.CheckConstraint(
            "source_type IN ('portal_page','official_guideline_pdf','government_notification','faq')",
            name="ck_scholarship_sources_source_type_valid",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_scholarship_sources"),
        sa.UniqueConstraint("official_url", name="uq_scholarship_sources_official_url"),
    )

    op.create_table(
        "scholarship_schemes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("scheme_code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column(
            "localized_names",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("coverage", sa.Text(), nullable=False),
        sa.Column("categories", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("education_levels", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("financial_benefits", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column(
            "localized_summaries",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "application_steps",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("application_start", sa.Date(), nullable=True),
        sa.Column("application_deadline", sa.Date(), nullable=True),
        sa.Column("deadline_status", sa.Text(), nullable=False),
        sa.Column("official_scheme_url", sa.Text(), nullable=False),
        sa.Column("official_application_url", sa.Text(), nullable=True),
        sa.Column("primary_source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("verification_status", sa.Text(), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("coverage IN ('gujarat_state','central')", name="ck_scholarship_schemes_coverage_valid"),
        sa.CheckConstraint(
            "categories <@ ARRAY['merit','means','category_specific','disability','gender_specific','special']::text[] "
            "AND cardinality(categories) >= 1",
            name="ck_scholarship_schemes_categories_valid",
        ),
        sa.CheckConstraint(
            "education_levels <@ ARRAY['ug','pg']::text[] AND cardinality(education_levels) >= 1",
            name="ck_scholarship_schemes_education_levels_valid",
        ),
        sa.CheckConstraint(
            "application_deadline IS NULL OR application_start IS NULL OR application_deadline >= application_start",
            name="ck_scholarship_schemes_application_dates_ordered",
        ),
        sa.CheckConstraint(
            "deadline_status IN ('published','not_published','closed','rolling','needs_reverification')",
            name="ck_scholarship_schemes_deadline_status_valid",
        ),
        sa.CheckConstraint(
            "(deadline_status = 'published' AND application_deadline IS NOT NULL) "
            "OR (deadline_status = 'not_published' AND application_deadline IS NULL) "
            "OR deadline_status IN ('closed','rolling','needs_reverification')",
            name="ck_scholarship_schemes_deadline_consistency",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(localized_names) = 'object' "
            "AND localized_names - ARRAY['en','gu','hi']::text[] = '{}'::jsonb",
            name="ck_scholarship_schemes_localized_names_keys_valid",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(localized_summaries) = 'object' "
            "AND localized_summaries - ARRAY['en','gu','hi']::text[] = '{}'::jsonb",
            name="ck_scholarship_schemes_localized_summaries_keys_valid",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(financial_benefits) = 'object'",
            name="ck_scholarship_schemes_financial_benefits_object",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(application_steps) = 'array'",
            name="ck_scholarship_schemes_application_steps_array",
        ),
        sa.CheckConstraint("official_scheme_url ~ '^https://'", name="ck_scholarship_schemes_official_scheme_url_https"),
        sa.CheckConstraint(
            "official_application_url IS NULL OR official_application_url ~ '^https://'",
            name="ck_scholarship_schemes_official_application_url_https",
        ),
        sa.CheckConstraint(
            "verification_status IN ('verified','draft','stale','archived')",
            name="ck_scholarship_schemes_verification_status_valid",
        ),
        sa.ForeignKeyConstraint(
            ["primary_source_id"],
            ["scholarship_sources.id"],
            name="fk_scholarship_schemes_primary_source_id_scholarship_sources",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_scholarship_schemes"),
        sa.UniqueConstraint("scheme_code", name="uq_scholarship_schemes_scheme_code"),
    )
    op.create_index(
        "ix_scholarship_schemes_status_coverage_deadline",
        "scholarship_schemes",
        ["verification_status", "coverage", "deadline_status"],
    )
    op.create_index("ix_scholarship_schemes_categories_gin", "scholarship_schemes", ["categories"], postgresql_using="gin")
    op.create_index(
        "ix_scholarship_schemes_education_levels_gin",
        "scholarship_schemes",
        ["education_levels"],
        postgresql_using="gin",
    )

    op.create_table(
        "eligibility_rule_groups",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("scheme_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("group_code", sa.Text(), nullable=False),
        sa.Column("condition_type", sa.Text(), nullable=False),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("display_order", sa.SmallInteger(), nullable=False, server_default=sa.text("1")),
        sa.CheckConstraint("condition_type IN ('all_of','any_of')", name="ck_eligibility_rule_groups_condition_type_valid"),
        sa.ForeignKeyConstraint(
            ["scheme_id"],
            ["scholarship_schemes.id"],
            name="fk_eligibility_rule_groups_scheme_id_scholarship_schemes",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_eligibility_rule_groups"),
        sa.UniqueConstraint("scheme_id", "group_code", name="uq_eligibility_rule_groups_scheme_group_code"),
        sa.UniqueConstraint("id", "scheme_id", name="uq_eligibility_rule_groups_id_scheme_id"),
    )
    op.create_index("ix_eligibility_rule_groups_scheme_order", "eligibility_rule_groups", ["scheme_id", "display_order"])

    op.create_table(
        "eligibility_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("scheme_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rule_group_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rule_code", sa.Text(), nullable=False),
        sa.Column("profile_field", sa.Text(), nullable=False),
        sa.Column("operator", sa.Text(), nullable=False),
        sa.Column("expected_value", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("exception_notes", sa.Text(), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rule_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "operator IN ('eq','neq','in','not_in','gt','gte','lt','lte','between','boolean_is','contains_any')",
            name="ck_eligibility_rules_operator_valid",
        ),
        sa.ForeignKeyConstraint(
            ["scheme_id"],
            ["scholarship_schemes.id"],
            name="fk_eligibility_rules_scheme_id_scholarship_schemes",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["rule_group_id", "scheme_id"],
            ["eligibility_rule_groups.id", "eligibility_rule_groups.scheme_id"],
            name="fk_eligibility_rules_group_scheme_composite",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["scholarship_sources.id"],
            name="fk_eligibility_rules_source_id_scholarship_sources",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_eligibility_rules"),
        sa.UniqueConstraint("scheme_id", "rule_code", "rule_version", name="uq_eligibility_rules_scheme_rule_version"),
    )
    op.create_index("ix_eligibility_rules_group_active", "eligibility_rules", ["rule_group_id", "is_active"])
    op.create_index("ix_eligibility_rules_scheme_active", "eligibility_rules", ["scheme_id", "is_active"])

    op.create_table(
        "scholarship_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("scheme_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_code", sa.Text(), nullable=False),
        sa.Column("document_name", sa.Text(), nullable=False),
        sa.Column(
            "localized_names",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("condition_note", sa.Text(), nullable=True),
        sa.Column("purpose", sa.Text(), nullable=True),
        sa.Column("official_instruction_ref", sa.Text(), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "jsonb_typeof(localized_names) = 'object' "
            "AND localized_names - ARRAY['en','gu','hi']::text[] = '{}'::jsonb",
            name="ck_scholarship_documents_localized_names_keys_valid",
        ),
        sa.CheckConstraint(
            "official_instruction_ref IS NULL OR official_instruction_ref ~ '^https://'",
            name="ck_scholarship_documents_official_instruction_ref_https",
        ),
        sa.ForeignKeyConstraint(
            ["scheme_id"],
            ["scholarship_schemes.id"],
            name="fk_scholarship_documents_scheme_id_scholarship_schemes",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["scholarship_sources.id"],
            name="fk_scholarship_documents_source_id_scholarship_sources",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_scholarship_documents"),
        sa.UniqueConstraint("scheme_id", "document_code", name="uq_scholarship_documents_scheme_document_code"),
    )
    op.create_index("ix_scholarship_documents_scheme_id", "scholarship_documents", ["scheme_id"])

    op.create_table(
        "scholarship_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("scheme_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chunk_type", sa.Text(), nullable=False),
        sa.Column("language", sa.Text(), nullable=False, server_default=sa.text("'en'")),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("search_vector", postgresql.TSVECTOR(), nullable=False),
        sa.Column("content_sha256", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "chunk_type IN ('overview','eligibility','benefits','documents','application_steps','faq')",
            name="ck_scholarship_chunks_chunk_type_valid",
        ),
        sa.CheckConstraint("language IN ('en','gu','hi')", name="ck_scholarship_chunks_language_valid"),
        sa.ForeignKeyConstraint(
            ["scheme_id"],
            ["scholarship_schemes.id"],
            name="fk_scholarship_chunks_scheme_id_scholarship_schemes",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["scholarship_sources.id"],
            name="fk_scholarship_chunks_source_id_scholarship_sources",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_scholarship_chunks"),
    )
    op.create_index(
        "ix_scholarship_chunks_search_vector_gin",
        "scholarship_chunks",
        ["search_vector"],
        postgresql_using="gin",
    )
    op.create_index(
        "ix_scholarship_chunks_content_trgm_gin",
        "scholarship_chunks",
        ["content"],
        postgresql_using="gin",
        postgresql_ops={"content": "gin_trgm_ops"},
    )
    op.create_index("ix_scholarship_chunks_scheme_language", "scholarship_chunks", ["scheme_id", "language"])

    # Multilingual full-text vector trigger: 'english' for en, 'simple' for gu/hi.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION scholarship_chunks_search_vector_update()
        RETURNS trigger AS $$
        BEGIN
            IF NEW.language = 'en' THEN
                NEW.search_vector := to_tsvector('english', coalesce(NEW.content, ''));
            ELSE
                NEW.search_vector := to_tsvector('simple', coalesce(NEW.content, ''));
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_scholarship_chunks_search_vector
        BEFORE INSERT OR UPDATE OF content, language
        ON scholarship_chunks
        FOR EACH ROW
        EXECUTE FUNCTION scholarship_chunks_search_vector_update();
        """
    )

    op.create_table(
        "scholarship_service_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("request_id", sa.Text(), nullable=False),
        sa.Column("scheme_code", sa.Text(), nullable=True),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column(
            "metadata_redacted",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "jsonb_typeof(metadata_redacted) = 'object'",
            name="ck_scholarship_service_audit_logs_metadata_redacted_object",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_scholarship_service_audit_logs"),
    )
    op.create_index(
        "ix_scholarship_service_audit_logs_created_at_desc",
        "scholarship_service_audit_logs",
        [sa.text("created_at DESC")],
    )
    op.create_index(
        "ix_scholarship_service_audit_logs_request_id",
        "scholarship_service_audit_logs",
        ["request_id"],
    )


def downgrade() -> None:
    op.drop_table("scholarship_service_audit_logs")
    op.execute("DROP TRIGGER IF EXISTS trg_scholarship_chunks_search_vector ON scholarship_chunks")
    op.execute("DROP FUNCTION IF EXISTS scholarship_chunks_search_vector_update()")
    op.drop_table("scholarship_chunks")
    op.drop_table("scholarship_documents")
    op.drop_table("eligibility_rules")
    op.drop_table("eligibility_rule_groups")
    op.drop_table("scholarship_schemes")
    op.drop_table("scholarship_sources")
