"""Strict Pydantic v2 request and response schemas for Conversational Assistant (Phase C6)."""

from datetime import datetime
from typing import Any

from pydantic import Field, field_validator

from app.schemas.documents import ScholarshipDocumentsResponse
from app.schemas.eligibility import EligibilityEvaluateResponse, StudentEligibilityProfile
from app.schemas.scholarships import ScholarshipSummaryResponse
from app.services.assistant.intent import AssistantIntent
from shared.common.enums import Language
from shared.schemas.common import StrictBaseModel


class AssistantCitationSchema(StrictBaseModel):
    source_url: str
    scheme_code: str | None = None
    label: str


class AssistantChatRequest(StrictBaseModel):
    """Strict chat request rejecting disallowed PII via `StudentEligibilityProfile`."""

    conversation_id: str | None = Field(default=None, min_length=6, max_length=64, pattern=r"^conv_[A-Za-z0-9_-]+$")
    message: str = Field(min_length=1, max_length=1000)
    language: Language | None = None
    context: StudentEligibilityProfile | None = None

    @field_validator("message")
    @classmethod
    def _reject_blank_message(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("message must contain non-whitespace characters.")
        return stripped


class AssistantChatResponse(StrictBaseModel):
    """Grounded conversational response (no internal DB UUIDs)."""

    conversation_id: str
    assistant_message: str
    detected_intent: AssistantIntent
    language: Language
    relevant_scholarships: list[ScholarshipSummaryResponse]
    eligibility_results: list[EligibilityEvaluateResponse]
    document_guidance: list[ScholarshipDocumentsResponse]
    citations: list[AssistantCitationSchema]
    follow_up_questions: list[str]
    clarification_required: bool
    llm_used: bool
    llm_status: str
    translation_fallback: bool
    disclaimer: str


class AssistantConversationSummarySchema(StrictBaseModel):
    conversation_id: str
    language: Language
    last_intent: str | None = None
    message_count: int
    created_at: datetime
    updated_at: datetime
    expires_at: datetime


class AssistantConversationListResponse(StrictBaseModel):
    conversations: list[AssistantConversationSummarySchema]
    total_conversations: int


class AssistantMessageSchema(StrictBaseModel):
    role: str
    content: str
    language: Language
    detected_intent: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AssistantConversationDetailResponse(StrictBaseModel):
    conversation_id: str
    language: Language
    last_intent: str | None = None
    message_count: int
    context_fields_present: list[str]
    messages: list[AssistantMessageSchema]
    created_at: datetime
    updated_at: datetime
    expires_at: datetime
