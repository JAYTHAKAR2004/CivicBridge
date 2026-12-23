"""Phase C6 Conversational Scholarship Assistant orchestration service.

Controlled 8-step workflow:
1. Load/create owned anonymous conversation (HMAC-hashed owner cookie).
2. Classify intent & language deterministically; merge minimal non-PII context.
3. Retrieve verified evidence via Phase C5 (`HybridRetrievalService`).
4. Call C3 discovery, C1 deterministic eligibility, and/or C4 document guidance.
5. Identify missing eligibility attributes for clarification.
6. Compose grounded response via LLM (if enabled) or safe deterministic fallback.
7. Persist minimized turn & refresh TTL.
8. Log safe operational metrics ONLY (never raw messages, credentials, or PII).
"""

import logging
import time
from typing import Any

from app.schemas.assistant import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantCitationSchema,
    AssistantConversationDetailResponse,
    AssistantConversationListResponse,
    AssistantConversationSummarySchema,
    AssistantMessageSchema,
)
from app.schemas.documents import ScholarshipDocumentsResponse
from app.schemas.eligibility import EligibilityEvaluateResponse
from app.schemas.retrieval import RetrievalResultItemSchema
from app.schemas.scholarships import ScholarshipSummaryResponse
from app.services.assistant.conversation_manager import (
    ConversationManager,
    merge_context_attributes,
)
from app.services.assistant.handlers import AssistantToolHandlers
from app.services.assistant.intent import AssistantIntent, classify_intent
from app.services.assistant.llm_provider import AssistantLLMProvider
from app.services.assistant.response_composer import ASSISTANT_DISCLAIMER, compose_response
from shared.common.enums import EligibilityStatus, Language

logger = logging.getLogger(__name__)


class ScholarshipAssistantService:
    """Coordinates C1, C3, C4, C5, conversation state, and optional Gemini explanation."""

    def __init__(
        self,
        *,
        conversation_manager: ConversationManager,
        handlers: AssistantToolHandlers,
        llm_provider: AssistantLLMProvider,
    ) -> None:
        self._conversations = conversation_manager
        self._handlers = handlers
        self._llm = llm_provider

    async def chat(
        self,
        *,
        owner_session_hash: str,
        request: AssistantChatRequest,
    ) -> AssistantChatResponse:
        total_started = time.perf_counter()

        # 1. Load or create owned conversation
        existing_lang = request.language or Language.EN
        conversation = await self._conversations.get_or_create(
            owner_session_hash=owner_session_hash,
            conversation_key=request.conversation_id,
            language=existing_lang,
        )
        prior_messages = await self._conversations.get_recent_messages(conversation)
        has_prior = len(prior_messages) > 0

        # Keep existing conversation language when caller didn't override explicitly.
        effective_explicit_lang = request.language
        if effective_explicit_lang is None and has_prior and conversation.language in ("en", "gu", "hi"):
            # Allow script auto-detection to override only if non-ASCII Indic script is typed.
            probe = classify_intent(request.message, explicit_language=None, has_prior_context=True)
            effective_explicit_lang = (
                probe.language
                if probe.language is not Language.EN
                else Language(conversation.language)
            )

        # 2. Deterministic intent & language understanding
        analysis = classify_intent(
            request.message,
            explicit_language=effective_explicit_lang,
            has_prior_context=has_prior,
        )

        # Merge minimal non-PII attributes (explicit request.context + extracted slots)
        merged_context: dict[str, Any] = dict(conversation.context_attributes or {})
        merged_context = merge_context_attributes(merged_context, analysis.extracted_attributes)
        if request.context is not None:
            merged_context = merge_context_attributes(
                merged_context,
                request.context.model_dump(mode="python", exclude_none=True),
            )

        # 3. Single retrieval source: Phase C5
        retrieval_started = time.perf_counter()
        evidence: list[RetrievalResultItemSchema] = []
        retrieval_method = "skipped"
        if analysis.intent is not AssistantIntent.OUT_OF_SCOPE:
            target_scheme = analysis.mentioned_schemes[0] if len(analysis.mentioned_schemes) == 1 else None
            retrieval_res = await self._handlers.search_evidence(
                query=request.message,
                language=analysis.language,
                scheme_code=target_scheme,
                education_level=merged_context.get("education_level"),
                top_k=6,
            )
            evidence = retrieval_res.results
            retrieval_method = retrieval_res.retrieval_method
        retrieval_latency_ms = round((time.perf_counter() - retrieval_started) * 1000, 2)

        # 4. Call allowlisted C3 / C1 / C4 services directly (never let LLM decide eligibility)
        relevant_scholarships: list[ScholarshipSummaryResponse] = []
        eligibility_results: list[EligibilityEvaluateResponse] = []
        document_guidance: list[ScholarshipDocumentsResponse] = []

        candidate_codes: list[str] = list(analysis.mentioned_schemes)
        for item in evidence:
            if item.scheme_code not in candidate_codes:
                candidate_codes.append(item.scheme_code)

        if analysis.intent in (
            AssistantIntent.SCHOLARSHIP_DISCOVERY,
            AssistantIntent.SCHOLARSHIP_COMPARISON,
            AssistantIntent.DEADLINE_AND_APPLICATION,
            AssistantIntent.ELIGIBILITY_ASSESSMENT,
            AssistantIntent.FOLLOW_UP_CLARIFICATION,
        ):
            income_for_filter = merged_context.get("annual_family_income")
            relevant_scholarships = await self._handlers.list_matching_schemes(
                education_level=merged_context.get("education_level"),
                income_ceiling=(
                    float(income_for_filter)
                    if isinstance(income_for_filter, (int, float))
                    else None
                ),
                page_size=5,
            )
            for s in relevant_scholarships:
                if s.scheme_code not in candidate_codes:
                    candidate_codes.append(s.scheme_code)

        # C1 deterministic eligibility evaluation when applicable
        if analysis.intent in (
            AssistantIntent.ELIGIBILITY_ASSESSMENT,
            AssistantIntent.SCHOLARSHIP_COMPARISON,
            AssistantIntent.FOLLOW_UP_CLARIFICATION,
        ) or (
            analysis.intent is AssistantIntent.SCHOLARSHIP_DISCOVERY
            and merged_context.get("annual_family_income") is not None
        ):
            for code in candidate_codes[:3]:
                res = await self._handlers.evaluate_eligibility(
                    scheme_code=code,
                    attributes=merged_context,
                )
                if res is not None:
                    eligibility_results.append(res)

        # C4 deterministic document guidance when requested
        if analysis.intent is AssistantIntent.DOCUMENT_GUIDANCE:
            for code in candidate_codes[:2]:
                dg = await self._handlers.get_documents(
                    scheme_code=code,
                    language=analysis.language,
                )
                if dg is not None:
                    document_guidance.append(dg)

        # 5. Compose grounded response (LLM optional explanation only)
        history_payload = [
            {"role": m.role, "content": m.content[:400]}
            for m in prior_messages[-6:]
        ]
        composed = await compose_response(
            llm_provider=self._llm,
            user_message=request.message,
            intent=analysis.intent,
            language=analysis.language,
            schemes=relevant_scholarships,
            evidence=evidence,
            eligibility_results=eligibility_results,
            document_guidance=document_guidance,
            sensitive_warning=analysis.contains_sensitive_warning,
            injection_suspected=analysis.prompt_injection_suspected,
            history=history_payload,
        )

        clarification_required = any(
            res.eligibility_status is EligibilityStatus.INSUFFICIENT_INFORMATION
            for res in eligibility_results
        ) and bool(composed.follow_up_questions)

        # 6. Persist minimized turn (redacted message stored only as non-sensitive notice if warned)
        stored_user_content = (
            "[redacted: message contained sensitive identifier warning]"
            if analysis.contains_sensitive_warning
            else request.message
        )
        await self._conversations.append_turn(
            conversation=conversation,
            user_message=stored_user_content,
            assistant_message=composed.assistant_message,
            language=analysis.language,
            detected_intent=analysis.intent.value,
            merged_context=merged_context,
            assistant_metadata={
                "llm_status": composed.llm_status,
                "retrieval_method": retrieval_method,
                "translation_fallback": composed.translation_fallback,
                "cited_urls": [c.source_url for c in composed.citations],
            },
        )

        total_latency_ms = round((time.perf_counter() - total_started) * 1000, 2)
        # Safe operational telemetry ONLY (never log raw user text, profile values, or API keys).
        logger.info(
            "Assistant turn completed",
            extra={
                "extra_data": {
                    "conversation_id": conversation.conversation_key,
                    "intent": analysis.intent.value,
                    "language": analysis.language.value,
                    "retrieval_method": retrieval_method,
                    "retrieval_latency_ms": retrieval_latency_ms,
                    "llm_status": composed.llm_status,
                    "llm_latency_ms": composed.llm_latency_ms,
                    "input_tokens": composed.input_tokens,
                    "output_tokens": composed.output_tokens,
                    "rejected_citations_count": composed.rejected_citations_count,
                    "total_latency_ms": total_latency_ms,
                }
            },
        )

        return AssistantChatResponse(
            conversation_id=conversation.conversation_key,
            assistant_message=composed.assistant_message,
            detected_intent=analysis.intent,
            language=analysis.language,
            relevant_scholarships=relevant_scholarships,
            eligibility_results=eligibility_results,
            document_guidance=document_guidance,
            citations=[
                AssistantCitationSchema(
                    source_url=c.source_url,
                    scheme_code=c.scheme_code,
                    label=c.label,
                )
                for c in composed.citations
            ],
            follow_up_questions=composed.follow_up_questions,
            clarification_required=clarification_required,
            llm_used=composed.llm_used,
            llm_status=composed.llm_status,
            translation_fallback=composed.translation_fallback,
            disclaimer=ASSISTANT_DISCLAIMER,
        )

    async def list_conversations(self, *, owner_session_hash: str) -> AssistantConversationListResponse:
        rows = await self._conversations.list_owned(owner_session_hash=owner_session_hash)
        items = [
            AssistantConversationSummarySchema(
                conversation_id=c.conversation_key,
                language=Language(c.language),
                last_intent=c.last_intent,
                message_count=c.message_count,
                created_at=c.created_at,
                updated_at=c.updated_at,
                expires_at=c.expires_at,
            )
            for c in rows
        ]
        return AssistantConversationListResponse(
            conversations=items,
            total_conversations=len(items),
        )

    async def get_conversation(
        self, *, owner_session_hash: str, conversation_id: str
    ) -> AssistantConversationDetailResponse:
        conv = await self._conversations.get_owned(
            owner_session_hash=owner_session_hash,
            conversation_key=conversation_id,
        )
        msgs = await self._conversations.get_all_messages(conv)
        return AssistantConversationDetailResponse(
            conversation_id=conv.conversation_key,
            language=Language(conv.language),
            last_intent=conv.last_intent,
            message_count=conv.message_count,
            context_fields_present=sorted((conv.context_attributes or {}).keys()),
            messages=[
                AssistantMessageSchema(
                    role=m.role,
                    content=m.content,
                    language=Language(m.language),
                    detected_intent=m.detected_intent,
                    metadata=dict(m.metadata_json or {}),
                    created_at=m.created_at,
                )
                for m in msgs
            ],
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            expires_at=conv.expires_at,
        )

    async def delete_conversation(
        self, *, owner_session_hash: str, conversation_id: str
    ) -> None:
        await self._conversations.delete_owned(
            owner_session_hash=owner_session_hash,
            conversation_key=conversation_id,
        )
