"""SQLAlchemy 2.x models for civicbridge_portal_db.

Strictly synchronized with docs/architecture/database-design.md (ACP v1.0 Phase 1).
Never store raw session tokens, raw CSRF tokens, or excluded sensitive PII.
"""

from datetime import date, datetime
from decimal import Decimal
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DDL,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    event,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    """Optional authenticated account for cross-device sync (guest sessions need no row)."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("preferred_language IN ('en','gu','hi')", name="preferred_language_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    email: Mapped[str] = mapped_column(CITEXT(), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_language: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'en'"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    sessions: Mapped[list["UserSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    profile: Mapped["StudentProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan", passive_deletes=True
    )
    saved_scholarships: Mapped[list["SavedScholarship"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )


class UserSession(Base):
    """DB-backed opaque session with instant revocation and CSRF token-hash binding."""

    __tablename__ = "user_sessions"
    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        Index("ix_user_sessions_user_id_revoked_at", "user_id", "revoked_at"),
        Index("ix_user_sessions_expires_at", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    csrf_token_hash: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    user_agent_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="sessions")


class StudentProfile(Base):
    """Minimized student profile (1:1 with user); progressive collection only."""

    __tablename__ = "student_profiles"
    __table_args__ = (
        CheckConstraint(
            "education_level IS NULL OR education_level IN ('ug','pg')",
            name="education_level_valid",
        ),
        CheckConstraint(
            "institution_type IS NULL OR institution_type IN "
            "('government','grant_in_aid','self_financed','private','central','unknown')",
            name="institution_type_valid",
        ),
        CheckConstraint(
            "academic_percentage IS NULL OR academic_percentage BETWEEN 0 AND 100",
            name="academic_percentage_range",
        ),
        CheckConstraint(
            "current_year_of_study IS NULL OR current_year_of_study BETWEEN 1 AND 6",
            name="current_year_range",
        ),
        CheckConstraint(
            "annual_family_income IS NULL OR annual_family_income >= 0",
            name="annual_family_income_non_negative",
        ),
        CheckConstraint(
            "income_band IS NULL OR income_band IN "
            "('below_1_lakh','1_to_2_lakh','2_to_3_lakh','3_to_6_lakh',"
            "'6_to_8_lakh','8_to_10_lakh','above_10_lakh')",
            name="income_band_valid",
        ),
        CheckConstraint("jsonb_typeof(extra_scheme_attributes) = 'object'", name="extra_attrs_is_object"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    study_state: Mapped[str | None] = mapped_column(Text, nullable=True)
    study_district: Mapped[str | None] = mapped_column(Text, nullable=True)
    education_level: Mapped[str | None] = mapped_column(Text, nullable=True)
    course_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    institution_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    academic_percentage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    current_year_of_study: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    annual_family_income: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    income_band: Mapped[str | None] = mapped_column(Text, nullable=True)
    reservation_category: Mapped[str | None] = mapped_column(Text, nullable=True)
    gender: Mapped[str | None] = mapped_column(Text, nullable=True)
    has_disability: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    domicile_state: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_minority: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    extra_scheme_attributes: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="profile")


class SavedScholarship(Base):
    """Snapshot bookmark of schemes discovered from Scholarship Services."""

    __tablename__ = "saved_scholarships"
    __table_args__ = (
        UniqueConstraint("user_id", "source_network_origin", "scheme_code", name="user_origin_scheme"),
        CheckConstraint("coverage IS NULL OR coverage IN ('gujarat_state','central')", name="coverage_valid"),
        CheckConstraint(
            "last_eligibility_status IS NULL OR last_eligibility_status IN "
            "('potentially_eligible','not_eligible','insufficient_information')",
            name="last_eligibility_status_valid",
        ),
        CheckConstraint(
            "deadline_status IN ('published','not_published','closed','rolling','needs_reverification')",
            name="deadline_status_valid",
        ),
        CheckConstraint(
            "(deadline_status = 'published' AND application_deadline IS NOT NULL) "
            "OR (deadline_status = 'not_published' AND application_deadline IS NULL) "
            "OR deadline_status IN ('closed','rolling','needs_reverification')",
            name="deadline_consistency",
        ),
        CheckConstraint(
            "official_scheme_url IS NULL OR official_scheme_url ~ '^https://'",
            name="official_scheme_url_https",
        ),
        CheckConstraint(
            "official_application_url IS NULL OR official_application_url ~ '^https://'",
            name="official_application_url_https",
        ),
        CheckConstraint(
            "scheme_verification_status IS NULL OR scheme_verification_status IN "
            "('verified','draft','stale','archived')",
            name="verification_status_valid",
        ),
        CheckConstraint(
            "jsonb_typeof(financial_benefits_snapshot) = 'object'",
            name="financial_benefits_snapshot_object",
        ),
        Index("ix_saved_scholarships_user_saved_at", "user_id", text("saved_at DESC")),
        Index(
            "ix_saved_scholarships_user_deadline",
            "user_id",
            "application_deadline",
            postgresql_where=text("application_deadline IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    scheme_code: Mapped[str] = mapped_column(Text, nullable=False)
    source_network_origin: Mapped[str] = mapped_column(Text, nullable=False)
    scheme_name: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    coverage: Mapped[str | None] = mapped_column(Text, nullable=True)
    financial_benefits_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    last_eligibility_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    application_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    deadline_status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'not_published'"))
    official_scheme_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    official_application_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    scheme_verification_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="saved_scholarships")
    checklist_items: Mapped[list["SavedScholarshipChecklistItem"]] = relationship(
        back_populates="saved_scholarship", cascade="all, delete-orphan", passive_deletes=True
    )


class SavedScholarshipChecklistItem(Base):
    """Per-document completion state for a saved scholarship."""

    __tablename__ = "saved_scholarship_checklist_items"
    __table_args__ = (
        UniqueConstraint("saved_scholarship_id", "document_code", name="saved_doc_code"),
        CheckConstraint(
            "official_instruction_ref IS NULL OR official_instruction_ref ~ '^https://'",
            name="official_instruction_ref_https",
        ),
        Index("ix_saved_checklist_saved_scholarship_id", "saved_scholarship_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    saved_scholarship_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("saved_scholarships.id", ondelete="CASCADE"), nullable=False
    )
    document_code: Mapped[str] = mapped_column(Text, nullable=False)
    document_name: Mapped[str] = mapped_column(Text, nullable=False)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    is_checked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    official_instruction_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    saved_scholarship: Mapped["SavedScholarship"] = relationship(back_populates="checklist_items")


class ConsentRecord(Base):
    """Append-only consent audit and revocation event log.

    Cross-row revocation invariants and append-only protections are enforced
    directly in PostgreSQL via BEFORE INSERT and BEFORE UPDATE OR DELETE
    triggers attached below (matching 0001_initial_portal_schema.py).
    """

    __tablename__ = "consent_records"
    __table_args__ = (
        CheckConstraint("decision IN ('approved','declined','revoked')", name="decision_valid"),
        CheckConstraint("scope IN ('single_request','session_origin')", name="scope_valid"),
        CheckConstraint(
            "decision != 'revoked' OR (revoked_at IS NOT NULL AND parent_consent_id IS NOT NULL)",
            name="revoked_requires_parent_and_timestamp",
        ),
        CheckConstraint(
            "decision = 'revoked' OR (revoked_at IS NULL AND parent_consent_id IS NULL)",
            name="non_revoked_forbids_parent_and_timestamp",
        ),
        Index("ix_consent_records_session_created", "session_hash", text("created_at DESC")),
        Index("ix_consent_records_user_created", "user_id", text("created_at DESC")),
        Index(
            "uq_consent_records_single_revocation_per_parent",
            "parent_consent_id",
            unique=True,
            postgresql_where=text("decision = 'revoked' AND parent_consent_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    parent_consent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("consent_records.id", ondelete="RESTRICT"), nullable=True
    )
    session_hash: Mapped[str] = mapped_column(Text, nullable=False)
    request_correlation_id: Mapped[str] = mapped_column(Text, nullable=False)
    destination_origin: Mapped[str] = mapped_column(Text, nullable=False)
    destination_network: Mapped[str] = mapped_column(Text, nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    decision: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


_CONSENT_VALIDATE_REVOCATION_FUNCTION_DDL = DDL(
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

_CONSENT_VALIDATE_REVOCATION_TRIGGER_DDL = DDL(
    """
    CREATE TRIGGER trg_consent_records_validate_revocation
    BEFORE INSERT ON consent_records
    FOR EACH ROW
    EXECUTE FUNCTION consent_records_validate_revocation();
    """
)

_CONSENT_APPEND_ONLY_FUNCTION_DDL = DDL(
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

_CONSENT_APPEND_ONLY_TRIGGER_DDL = DDL(
    """
    CREATE TRIGGER trg_consent_records_append_only
    BEFORE UPDATE OR DELETE ON consent_records
    FOR EACH ROW
    EXECUTE FUNCTION consent_records_enforce_append_only();
    """
)

event.listen(
    ConsentRecord.__table__,
    "after_create",
    _CONSENT_VALIDATE_REVOCATION_FUNCTION_DDL.execute_if(dialect="postgresql"),
)
event.listen(
    ConsentRecord.__table__,
    "after_create",
    _CONSENT_VALIDATE_REVOCATION_TRIGGER_DDL.execute_if(dialect="postgresql"),
)
event.listen(
    ConsentRecord.__table__,
    "after_create",
    _CONSENT_APPEND_ONLY_FUNCTION_DDL.execute_if(dialect="postgresql"),
)
event.listen(
    ConsentRecord.__table__,
    "after_create",
    _CONSENT_APPEND_ONLY_TRIGGER_DDL.execute_if(dialect="postgresql"),
)


class AuditLog(Base):
    """Append-only redacted security and compliance audit trail."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint("jsonb_typeof(metadata_redacted) = 'object'", name="metadata_redacted_object"),
        Index("ix_audit_logs_created_at_desc", text("created_at DESC")),
        Index("ix_audit_logs_request_id", "request_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    resource_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    resource_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_id: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_redacted: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
