"""SQLAlchemy 2.x models for civicbridge_scholarships_db.

Strictly synchronized with docs/architecture/database-design.md (ACP v1.0 Phase 1).
`scholarship_embeddings` is intentionally omitted in Phase A until the embedding
model and vector dimension are finalized.
"""

from datetime import date, datetime
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ScholarshipSource(Base):
    """Authoritative official government source provenance."""

    __tablename__ = "scholarship_sources"
    __table_args__ = (
        CheckConstraint("official_url ~ '^https://'", name="official_url_https"),
        CheckConstraint(
            "source_type IN ('portal_page','official_guideline_pdf','government_notification','faq')",
            name="source_type_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    portal_name: Mapped[str] = mapped_column(Text, nullable=False)
    authority: Mapped[str] = mapped_column(Text, nullable=False)
    official_url: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    source_type: Mapped[str] = mapped_column(Text, nullable=False)
    source_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    content_sha256: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))


class ScholarshipScheme(Base):
    """Verified scholarship scheme catalogue record with structured application steps."""

    __tablename__ = "scholarship_schemes"
    __table_args__ = (
        CheckConstraint("coverage IN ('gujarat_state','central')", name="coverage_valid"),
        CheckConstraint(
            "categories <@ ARRAY['merit','means','category_specific','disability','gender_specific','special']::text[] "
            "AND cardinality(categories) >= 1",
            name="categories_valid",
        ),
        CheckConstraint(
            "education_levels <@ ARRAY['ug','pg']::text[] AND cardinality(education_levels) >= 1",
            name="education_levels_valid",
        ),
        CheckConstraint(
            "application_deadline IS NULL OR application_start IS NULL OR application_deadline >= application_start",
            name="application_dates_ordered",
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
            "jsonb_typeof(localized_names) = 'object' "
            "AND localized_names - ARRAY['en','gu','hi']::text[] = '{}'::jsonb",
            name="localized_names_keys_valid",
        ),
        CheckConstraint(
            "jsonb_typeof(localized_summaries) = 'object' "
            "AND localized_summaries - ARRAY['en','gu','hi']::text[] = '{}'::jsonb",
            name="localized_summaries_keys_valid",
        ),
        CheckConstraint("jsonb_typeof(financial_benefits) = 'object'", name="financial_benefits_object"),
        CheckConstraint("jsonb_typeof(application_steps) = 'array'", name="application_steps_array"),
        CheckConstraint("official_scheme_url ~ '^https://'", name="official_scheme_url_https"),
        CheckConstraint(
            "official_application_url IS NULL OR official_application_url ~ '^https://'",
            name="official_application_url_https",
        ),
        CheckConstraint(
            "verification_status IN ('verified','draft','stale','archived')",
            name="verification_status_valid",
        ),
        Index(
            "ix_scholarship_schemes_status_coverage_deadline",
            "verification_status",
            "coverage",
            "deadline_status",
        ),
        Index("ix_scholarship_schemes_categories_gin", "categories", postgresql_using="gin"),
        Index("ix_scholarship_schemes_education_levels_gin", "education_levels", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    scheme_code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    localized_names: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    coverage: Mapped[str] = mapped_column(Text, nullable=False)
    categories: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    education_levels: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    financial_benefits: Mapped[dict] = mapped_column(JSONB, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    localized_summaries: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    application_steps: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    application_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    application_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    deadline_status: Mapped[str] = mapped_column(Text, nullable=False)
    official_scheme_url: Mapped[str] = mapped_column(Text, nullable=False)
    official_application_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarship_sources.id"), nullable=False
    )
    verification_status: Mapped[str] = mapped_column(Text, nullable=False)
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    rule_groups: Mapped[list["EligibilityRuleGroup"]] = relationship(
        back_populates="scheme", cascade="all, delete-orphan", passive_deletes=True
    )
    documents: Mapped[list["ScholarshipDocument"]] = relationship(
        back_populates="scheme", cascade="all, delete-orphan", passive_deletes=True
    )
    chunks: Mapped[list["ScholarshipChunk"]] = relationship(
        back_populates="scheme", cascade="all, delete-orphan", passive_deletes=True
    )


class EligibilityRuleGroup(Base):
    """Single-combinator rule group preventing contradictory all_of/any_of rules."""

    __tablename__ = "eligibility_rule_groups"
    __table_args__ = (
        UniqueConstraint("scheme_id", "group_code", name="scheme_group_code"),
        UniqueConstraint("id", "scheme_id", name="id_scheme_id"),
        CheckConstraint("condition_type IN ('all_of','any_of')", name="condition_type_valid"),
        Index("ix_eligibility_rule_groups_scheme_order", "scheme_id", "display_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    scheme_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarship_schemes.id", ondelete="CASCADE"), nullable=False
    )
    group_code: Mapped[str] = mapped_column(Text, nullable=False)
    condition_type: Mapped[str] = mapped_column(Text, nullable=False)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("1"))

    scheme: Mapped["ScholarshipScheme"] = relationship(back_populates="rule_groups")
    rules: Mapped[list["EligibilityRule"]] = relationship(
        back_populates="rule_group",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="[EligibilityRule.rule_group_id, EligibilityRule.scheme_id]",
    )


class EligibilityRule(Base):
    """Deterministic eligibility rule bound to a same-scheme group via composite FK."""

    __tablename__ = "eligibility_rules"
    __table_args__ = (
        UniqueConstraint("scheme_id", "rule_code", "rule_version", name="scheme_rule_version"),
        ForeignKeyConstraint(
            ["rule_group_id", "scheme_id"],
            ["eligibility_rule_groups.id", "eligibility_rule_groups.scheme_id"],
            name="fk_eligibility_rules_group_scheme_composite",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "operator IN ('eq','neq','in','not_in','gt','gte','lt','lte','between','boolean_is','contains_any')",
            name="operator_valid",
        ),
        Index("ix_eligibility_rules_group_active", "rule_group_id", "is_active"),
        Index("ix_eligibility_rules_scheme_active", "scheme_id", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    scheme_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarship_schemes.id", ondelete="CASCADE"), nullable=False
    )
    rule_group_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    rule_code: Mapped[str] = mapped_column(Text, nullable=False)
    profile_field: Mapped[str] = mapped_column(Text, nullable=False)
    operator: Mapped[str] = mapped_column(Text, nullable=False)
    expected_value: Mapped[object] = mapped_column(JSONB, nullable=False)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    exception_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarship_sources.id"), nullable=False
    )
    rule_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    rule_group: Mapped["EligibilityRuleGroup"] = relationship(
        back_populates="rules",
        foreign_keys="[EligibilityRule.rule_group_id, EligibilityRule.scheme_id]",
    )


class ScholarshipDocument(Base):
    """Scheme-specific required or conditional document checklist item."""

    __tablename__ = "scholarship_documents"
    __table_args__ = (
        UniqueConstraint("scheme_id", "document_code", name="scheme_document_code"),
        CheckConstraint(
            "jsonb_typeof(localized_names) = 'object' "
            "AND localized_names - ARRAY['en','gu','hi']::text[] = '{}'::jsonb",
            name="localized_names_keys_valid",
        ),
        CheckConstraint(
            "official_instruction_ref IS NULL OR official_instruction_ref ~ '^https://'",
            name="official_instruction_ref_https",
        ),
        Index("ix_scholarship_documents_scheme_id", "scheme_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    scheme_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarship_schemes.id", ondelete="CASCADE"), nullable=False
    )
    document_code: Mapped[str] = mapped_column(Text, nullable=False)
    document_name: Mapped[str] = mapped_column(Text, nullable=False)
    localized_names: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    condition_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    purpose: Mapped[str | None] = mapped_column(Text, nullable=True)
    official_instruction_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarship_sources.id"), nullable=False
    )
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    scheme: Mapped["ScholarshipScheme"] = relationship(back_populates="documents")


class ScholarshipChunk(Base):
    """Provenance-linked text chunk with multilingual PostgreSQL tsvector.

    PostgreSQL trigger populates `search_vector` using 'english' for language='en'
    and 'simple' for Gujarati ('gu') and Hindi ('hi'). Unicode NFC normalization
    is enforced at ingestion and query time.
    """

    __tablename__ = "scholarship_chunks"
    __table_args__ = (
        UniqueConstraint("chunk_key", name="chunk_key"),
        CheckConstraint(
            "chunk_type IN ('overview','eligibility','benefits','documents','application_steps','faq')",
            name="chunk_type_valid",
        ),
        CheckConstraint("language IN ('en','gu','hi')", name="language_valid"),
        CheckConstraint("chunk_index >= 0", name="chunk_index_non_negative"),
        Index("ix_scholarship_chunks_search_vector_gin", "search_vector", postgresql_using="gin"),
        Index(
            "ix_scholarship_chunks_content_trgm_gin",
            "content",
            postgresql_using="gin",
            postgresql_ops={"content": "gin_trgm_ops"},
        ),
        Index("ix_scholarship_chunks_scheme_language", "scheme_id", "language"),
        Index(
            "ix_scholarship_chunks_scheme_document_code",
            "scheme_id",
            "document_code",
            postgresql_where=text("document_code IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    chunk_key: Mapped[str] = mapped_column(Text, nullable=False)
    scheme_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarship_schemes.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarship_sources.id"), nullable=False
    )
    document_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    section_heading: Mapped[str | None] = mapped_column(Text, nullable=True)
    chunk_index: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("0"))
    chunk_type: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'en'"))
    content: Mapped[str] = mapped_column(Text, nullable=False)
    search_vector: Mapped[str] = mapped_column(TSVECTOR, nullable=False)
    content_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    scheme: Mapped["ScholarshipScheme"] = relationship(back_populates="chunks")
    embeddings: Mapped[list["ScholarshipEmbedding"]] = relationship(
        back_populates="chunk", cascade="all, delete-orphan", passive_deletes=True
    )


EMBEDDING_DIMENSION = 768


class ScholarshipEmbedding(Base):
    """Model- and version-isolated 768-dimensional pgvector embeddings (Phase C5)."""

    __tablename__ = "scholarship_embeddings"
    __table_args__ = (
        UniqueConstraint("chunk_id", "embedding_model", "embedding_version", name="chunk_model_version"),
        CheckConstraint(f"embedding_dim = {EMBEDDING_DIMENSION}", name="embedding_dim_768"),
        Index(
            "ix_scholarship_embeddings_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index(
            "ix_scholarship_embeddings_model_version",
            "embedding_model",
            "embedding_version",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    chunk_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scholarship_chunks.id", ondelete="CASCADE"), nullable=False
    )
    embedding_model: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_version: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_dim: Mapped[int] = mapped_column(Integer, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSION), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    chunk: Mapped["ScholarshipChunk"] = relationship(back_populates="embeddings")


class ScholarshipServiceAuditLog(Base):
    """Anonymized operational and curation audit log (no student PII or LLM keys).

    Table name matches authoritative docs/architecture/database-design.md Section 4.8.
    """

    __tablename__ = "scholarship_service_audit_logs"
    __table_args__ = (
        CheckConstraint("jsonb_typeof(metadata_redacted) = 'object'", name="metadata_redacted_object"),
        Index("ix_scholarship_service_audit_logs_created_at_desc", text("created_at DESC")),
        Index("ix_scholarship_service_audit_logs_request_id", "request_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    request_id: Mapped[str] = mapped_column(Text, nullable=False)
    scheme_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    outcome: Mapped[str] = mapped_column(Text, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metadata_redacted: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class AssistantConversation(Base):
    """Anonymous session-scoped conversational workspace on Origin B (Phase C6).

    NOTE: `owner_session_hash` is a keyed HMAC-SHA256 digest of an opaque random
    session cookie used strictly to scope conversation ownership. It is NOT a
    user account or authentication system (user auth lives on Citizen Portal).
    """

    __tablename__ = "assistant_conversations"
    __table_args__ = (
        UniqueConstraint("conversation_key", name="conversation_key"),
        CheckConstraint("language IN ('en','gu','hi')", name="language_valid"),
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        CheckConstraint("jsonb_typeof(context_attributes) = 'object'", name="context_object"),
        Index("ix_assistant_conversations_owner_updated", "owner_session_hash", text("updated_at DESC")),
        Index("ix_assistant_conversations_expires_at", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    conversation_key: Mapped[str] = mapped_column(Text, nullable=False)
    owner_session_hash: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'en'"))
    context_attributes: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    last_intent: Mapped[str | None] = mapped_column(Text, nullable=True)
    message_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    messages: Mapped[list["AssistantMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", passive_deletes=True
    )


class AssistantMessage(Base):
    """Minimized conversational turn belonging to an `assistant_conversations` row."""

    __tablename__ = "assistant_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user','assistant')", name="role_valid"),
        CheckConstraint("language IN ('en','gu','hi')", name="language_valid"),
        CheckConstraint("jsonb_typeof(metadata_json) = 'object'", name="metadata_object"),
        Index("ix_assistant_messages_conversation_created", "conversation_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("assistant_conversations.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'en'"))
    detected_intent: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    conversation: Mapped["AssistantConversation"] = relationship(back_populates="messages")
