"""Strict Pydantic v2 response schemas for Document Guidance (Phase C4)."""

from datetime import datetime
from typing import Any

from app.schemas.scholarships import OfficialSourceSchema
from shared.common.enums import Language
from shared.schemas.common import StrictBaseModel


class DocumentGuidanceItemSchema(StrictBaseModel):
    """Public guidance item for a single scheme-specific document requirement.

    Fields without verified database records (`issuing_authority`,
    `accepted_formats`, `instructions`, `official_instruction_ref`) remain null
    rather than containing fabricated values.
    """

    document_code: str
    document_name: str
    description: str | None = None
    is_mandatory: bool
    condition_note: str | None = None
    issuing_authority: str | None = None
    accepted_formats: list[str] | None = None
    instructions: str | None = None
    official_instruction_ref: str | None = None
    source_reference: str
    last_verified_at: datetime
    translation_fallback: bool


class ScholarshipDocumentsResponse(StrictBaseModel):
    """Deterministic document checklist guidance response for a single scheme."""

    scholarship_id: str
    scheme_name: str
    official_application_url: str | None = None
    application_steps: list[dict[str, Any]]
    documents: list[DocumentGuidanceItemSchema]
    total_documents: int
    mandatory_count: int
    optional_count: int
    official_sources: list[OfficialSourceSchema]
    verification_status: str
    is_stale: bool
    staleness_warning: str | None = None
    last_verified_at: datetime
    language: Language
    disclaimer: str
