"""Regression tests for Phase C6-01 centralized privacy boundary.

Verifies that raw sensitive data (Aadhaar, PAN, IFSC, bank account, card, phone,
email, passwords, OTPs, API keys, Bearer tokens) NEVER reaches C5 retrieval,
external embedding providers, Gemini LLM prompts, prior-turn history payloads,
application logs, or PostgreSQL persistence. Zero live external calls are made.
"""

import asyncio
import logging
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from shared.common.enums import EligibilityStatus, Language

from app.schemas.assistant import AssistantChatRequest
from app.schemas.eligibility import EligibilityEvaluateResponse
from app.schemas.retrieval import RetrievalResultItemSchema, RetrievalSearchResponse
from app.services.assistant.handlers import AssistantToolHandlers
from app.services.assistant.intent import AssistantIntent
from app.services.assistant.llm_provider import LLMGenerationResult, parse_llm_draft_json
from app.services.assistant.privacy import (
    REDACTED_AADHAAR,
    REDACTED_BANK_ACCOUNT,
    REDACTED_CARD,
    REDACTED_EMAIL,
    REDACTED_PAN,
    REDACTED_PHONE,
    REDACTED_UPI,
    STORED_UNSAFE_NOTICE,
    redact_history_entries,
    sanitize_user_text,
)
from app.services.assistant.response_composer import compose_response
from app.services.assistant_service import ScholarshipAssistantService


def _sample_evidence() -> RetrievalResultItemSchema:
    return RetrievalResultItemSchema(
        chunk_id="chunk_mysy_docs_1",
        scheme_code="GJ-MYSY-UG",
        scheme_name="Mukhyamantri Yuva Swavalamban Yojana",
        document_code="income_certificate",
        chunk_type="documents",
        section_heading="Documents",
        language=Language.EN,
        content="Income certificate and marksheet are required for MYSY.",
        source_reference="https://mysy.guj.nic.in",
        source_type="official_portal",
        verification_status="verified",
        last_verified_at=datetime(2026, 12, 1, tzinfo=UTC),
        is_stale=False,
        bm25_rank=1,
        bm25_score=0.9,
        vector_rank=None,
        vector_score=None,
        rrf_score=0.016,
        source_tier=1,
        final_rank=1,
    )


def _sample_eligibility(status: EligibilityStatus) -> EligibilityEvaluateResponse:
    return EligibilityEvaluateResponse(
        scholarship_id="GJ-MYSY-UG",
        eligibility_status=status,
        status_label=status.value,
        evaluated_at=datetime(2026, 12, 1, tzinfo=UTC),
        satisfied_criteria=[],
        unmet_criteria=[],
        missing_information=[],
        warnings=[],
        explanation="Deterministic rule evaluation outcome.",
        profile_fields_used=["annual_family_income"],
        disclaimer="Guidance only — not official approval.",
    )


class _FakeConversationManager:
    def __init__(self, prior_messages: list[SimpleNamespace] | None = None) -> None:
        self.conv = SimpleNamespace(
            id="internal-id-never-returned",
            conversation_key="conv_privacy_test_1",
            language="en",
            context_attributes={},
            last_intent=None,
            message_count=0,
            created_at=datetime(2026, 12, 1, tzinfo=UTC),
            updated_at=datetime(2026, 12, 1, tzinfo=UTC),
            expires_at=datetime(2026, 12, 8, tzinfo=UTC),
        )
        self.prior_messages = prior_messages or []
        self.saved_turns: list[dict] = []

    async def get_or_create(self, **kwargs):
        return self.conv

    async def get_recent_messages(self, conversation):
        return self.prior_messages

    async def append_turn(self, **kwargs):
        self.saved_turns.append(kwargs)
        self.conv.context_attributes = kwargs["merged_context"]
        self.conv.message_count += 2


class _SpyRetrievalService:
    def __init__(self) -> None:
        self.queries: list[str] = []

    async def search(self, request) -> RetrievalSearchResponse:
        self.queries.append(request.query)
        return RetrievalSearchResponse(
            query=request.query,
            language=request.language,
            retrieval_method="bm25_only",
            lexical_match_mode="strict_and",
            rrf_k=60,
            total_results=1,
            results=[_sample_evidence()],
        )


class _SpyDiscoveryService:
    async def list_scholarships(self, filters):
        return SimpleNamespace(items=[])

    async def get_scholarship_detail(self, scheme_code: str):
        return SimpleNamespace(scheme_code=scheme_code, verification_status="verified")


class _SpyEligibilityService:
    def __init__(self, status: EligibilityStatus = EligibilityStatus.NOT_ELIGIBLE) -> None:
        self.status = status
        self.calls: list[tuple[str, dict]] = []

    async def evaluate(self, *, scholarship_id: str, student_profile):
        self.calls.append((scholarship_id, student_profile.model_dump(exclude_none=True)))
        return _sample_eligibility(self.status)


class _SpyDocumentService:
    async def get_documents(self, *, scholarship_id: str, language: Language):
        return None


class _SpyLLMProvider:
    def __init__(self, reply_text: str = "Grounded MYSY response.") -> None:
        self.provider_name = "gemini"
        self.model_name = "gemini-2.5-flash"
        self.is_enabled = True
        self.reply_text = reply_text
        self.payloads: list[str] = []

    async def generate_explanation(
        self, *, system_prompt: str, user_payload: str
    ) -> LLMGenerationResult:
        self.payloads.append(user_payload)
        draft = parse_llm_draft_json(
            '{"assistant_message": "'
            + self.reply_text
            + '", "cited_urls": ["https://mysy.guj.nic.in"], "follow_up_questions": []}'
        )
        return LLMGenerationResult(
            draft=draft,
            provider_name=self.provider_name,
            model_name=self.model_name,
            latency_ms=4.0,
            input_tokens=50,
            output_tokens=20,
        )


def _build_service(
    *,
    prior_messages: list[SimpleNamespace] | None = None,
    llm_reply: str = "Grounded MYSY response.",
    eligibility_status: EligibilityStatus = EligibilityStatus.NOT_ELIGIBLE,
):
    conv_mgr = _FakeConversationManager(prior_messages=prior_messages)
    retrieval_spy = _SpyRetrievalService()
    elig_spy = _SpyEligibilityService(status=eligibility_status)
    handlers = AssistantToolHandlers(
        discovery_service=_SpyDiscoveryService(),
        retrieval_service=retrieval_spy,
        eligibility_service=elig_spy,
        document_service=_SpyDocumentService(),
    )
    llm_spy = _SpyLLMProvider(reply_text=llm_reply)
    service = ScholarshipAssistantService(
        conversation_manager=conv_mgr,
        handlers=handlers,
        llm_provider=llm_spy,
    )
    return service, conv_mgr, retrieval_spy, elig_spy, llm_spy


def test_sanitize_user_text_redacts_structured_ids_and_preserves_safe_queries() -> None:
    clean = "I am studying engineering in Gujarat. My family income is 250000."
    res_clean = sanitize_user_text(clean)
    assert res_clean.contains_sensitive_data is False
    assert res_clean.allow_external_processing is True
    assert res_clean.safe_message == clean
    assert res_clean.stored_message == clean

    raw_multi = (
        "My Aadhaar is 1234 5678 9012, PAN ABCDE1234F, email student@example.edu, "
        "phone +91 98765 43210 — what documents do I need for MYSY?"
    )
    res_redacted = sanitize_user_text(raw_multi)
    assert res_redacted.contains_sensitive_data is True
    assert res_redacted.allow_external_processing is True
    assert "1234 5678 9012" not in res_redacted.safe_message
    assert "ABCDE1234F" not in res_redacted.safe_message
    assert "student@example.edu" not in res_redacted.safe_message
    assert "98765 43210" not in res_redacted.safe_message
    assert REDACTED_AADHAAR in res_redacted.safe_message
    assert REDACTED_PAN in res_redacted.safe_message
    assert REDACTED_EMAIL in res_redacted.safe_message
    assert REDACTED_PHONE in res_redacted.safe_message
    assert "documents do I need for MYSY" in res_redacted.safe_message


@pytest.mark.parametrize(
    "unsafe_message",
    [
        "My password is SuperSecretPassword123 for MYSY portal",
        "my password hunter2 help with scholarship",
        "Here is my OTP 483920 for Digital Gujarat login",
        "Use Bearer eyJhbGciOiJIUzI1NiJ9.abcdefghijkl.mnopqrstuvwx to check status",
        "My Gemini key is AIzaSyFakeTestKey1234567890",
        "1234 5678 9012",
        "My PAN is ABCDE1234F",
        "My bank details are 12345 67890 for scholarship",
        "My family income is 250000 and my Aadhaar is 1234 5678 9012, am I eligible for MYSY?",
    ],
)
def test_sanitize_user_text_fails_closed_for_unsafe_or_ambiguous_inputs(
    unsafe_message: str,
) -> None:
    res = sanitize_user_text(unsafe_message)
    assert res.contains_sensitive_data is True
    assert res.allow_external_processing is False
    assert res.stored_message == STORED_UNSAFE_NOTICE
    assert res.safe_message == STORED_UNSAFE_NOTICE


def test_raw_sensitive_data_never_reaches_retrieval_llm_db_or_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    service, conv_mgr, retrieval_spy, _elig_spy, llm_spy = _build_service()
    aadhaar = "1234 5678 9012"
    pan = "ABCDE1234F"
    raw_message = (
        f"My Aadhaar is {aadhaar} and PAN {pan}. What scholarships are available for Gujarat UG?"
    )

    caplog.set_level(logging.INFO, logger="app.services.assistant_service")
    resp = asyncio.run(
        service.chat(
            owner_session_hash="hash_owner_1",
            request=AssistantChatRequest(message=raw_message),
        )
    )

    # 1. Retrieval received ONLY redacted query
    assert len(retrieval_spy.queries) == 1
    assert aadhaar not in retrieval_spy.queries[0]
    assert pan not in retrieval_spy.queries[0]
    assert REDACTED_AADHAAR in retrieval_spy.queries[0]
    assert REDACTED_PAN in retrieval_spy.queries[0]

    # 2. Gemini LLM received ONLY redacted prompt payload
    assert len(llm_spy.payloads) == 1
    assert aadhaar not in llm_spy.payloads[0]
    assert pan not in llm_spy.payloads[0]
    assert REDACTED_AADHAAR in llm_spy.payloads[0]
    assert REDACTED_PAN in llm_spy.payloads[0]

    # 3. DB persistence stored redacted text and did NOT treat parsed slots as verified facts
    assert len(conv_mgr.saved_turns) == 1
    saved = conv_mgr.saved_turns[0]
    assert aadhaar not in saved["user_message"]
    assert pan not in saved["user_message"]
    assert REDACTED_AADHAAR in saved["user_message"]
    assert saved["merged_context"] == {}

    # 4. Operational logs contain zero raw sensitive content
    log_text = " ".join(
        rec.getMessage() + str(getattr(rec, "extra_data", "")) for rec in caplog.records
    )
    assert aadhaar not in log_text
    assert pan not in log_text
    assert raw_message not in log_text
    assert resp.llm_used is True


def test_unsafe_sensitive_input_short_circuits_retrieval_and_llm(
    caplog: pytest.LogCaptureFixture,
) -> None:
    service, conv_mgr, retrieval_spy, elig_spy, llm_spy = _build_service()
    raw_secret = "SuperSecret!Pass2026"
    raw_message = f"My password is {raw_secret} and my income is 2 lakh. Check MYSY eligibility."

    caplog.set_level(logging.INFO, logger="app.services.assistant_service")
    resp = asyncio.run(
        service.chat(
            owner_session_hash="hash_owner_1",
            request=AssistantChatRequest(message=raw_message),
        )
    )

    assert retrieval_spy.queries == []
    assert llm_spy.payloads == []
    assert elig_spy.calls == []
    assert resp.llm_used is False
    assert resp.llm_status == "skipped_privacy"
    assert resp.clarification_required is True
    assert raw_secret not in resp.assistant_message

    saved = conv_mgr.saved_turns[0]
    assert saved["user_message"] == STORED_UNSAFE_NOTICE
    assert raw_secret not in saved["user_message"]
    assert saved["merged_context"] == {}

    log_text = " ".join(
        rec.getMessage() + str(getattr(rec, "extra_data", "")) for rec in caplog.records
    )
    assert raw_secret not in log_text
    assert raw_message not in log_text


def test_non_sensitive_query_and_deterministic_eligibility_preserved() -> None:
    service, conv_mgr, retrieval_spy, elig_spy, llm_spy = _build_service(
        llm_reply="You are eligible for MYSY!",
        eligibility_status=EligibilityStatus.NOT_ELIGIBLE,
    )
    raw_message = "Am I eligible for MYSY in Gujarat? My family income is 9 lakh."
    resp = asyncio.run(
        service.chat(
            owner_session_hash="hash_owner_1",
            request=AssistantChatRequest(message=raw_message),
        )
    )

    assert retrieval_spy.queries == [raw_message]
    assert len(llm_spy.payloads) == 1
    assert len(elig_spy.calls) >= 1
    assert conv_mgr.saved_turns[0]["user_message"] == raw_message
    assert conv_mgr.saved_turns[0]["merged_context"]["annual_family_income"] == 900000
    # LLM prose cannot override structured deterministic C1 eligibility result
    assert resp.eligibility_results[0].eligibility_status is EligibilityStatus.NOT_ELIGIBLE


def test_direct_handler_and_composer_defense_in_depth_and_history_redaction() -> None:
    # Direct handler call with unsafe secret never hits underlying retrieval/embedding service.
    retrieval_spy = _SpyRetrievalService()
    handlers = AssistantToolHandlers(
        discovery_service=_SpyDiscoveryService(),
        retrieval_service=retrieval_spy,
        eligibility_service=_SpyEligibilityService(),
        document_service=_SpyDocumentService(),
    )
    empty = asyncio.run(
        handlers.search_evidence(
            query="My OTP is 998877 for login",
            language=Language.EN,
        )
    )
    assert retrieval_spy.queries == []
    assert empty.total_results == 0
    assert empty.vector_unavailable_reason == "privacy_short_circuit"

    # Prior unredacted history is sanitized before reaching Gemini.
    dirty_history = [
        {"role": "user", "content": "Old turn with Aadhaar 1234 5678 9012 for MYSY docs"},
        {"role": "assistant", "content": "Echoed secret password is OldPassword123"},
    ]
    cleaned_history = redact_history_entries(dirty_history)
    assert "1234 5678 9012" not in cleaned_history[0]["content"]
    assert REDACTED_AADHAAR in cleaned_history[0]["content"]
    assert "OldPassword123" not in cleaned_history[1]["content"]
    assert cleaned_history[1]["content"] == STORED_UNSAFE_NOTICE

    # Direct compose_response call never leaks raw PAN or dirty history to LLM.
    llm_spy = _SpyLLMProvider()
    asyncio.run(
        compose_response(
            llm_provider=llm_spy,
            user_message="My PAN ABCDE1234F, tell me MYSY docs",
            intent=AssistantIntent.DOCUMENT_GUIDANCE,
            language=Language.EN,
            schemes=[],
            evidence=[_sample_evidence()],
            eligibility_results=[],
            document_guidance=[],
            sensitive_warning=False,
            injection_suspected=False,
            history=dirty_history,
        )
    )
    assert len(llm_spy.payloads) == 1
    assert "ABCDE1234F" not in llm_spy.payloads[0]
    assert "1234 5678 9012" not in llm_spy.payloads[0]
    assert "OldPassword123" not in llm_spy.payloads[0]

    # Direct compose_response call with fail-closed credential skips LLM entirely.
    llm_skip = _SpyLLMProvider()
    out = asyncio.run(
        compose_response(
            llm_provider=llm_skip,
            user_message="My password is VerySecretValue999",
            intent=AssistantIntent.FOLLOW_UP_CLARIFICATION,
            language=Language.GU,
            schemes=[],
            evidence=[_sample_evidence()],
            eligibility_results=[],
            document_guidance=[],
            sensitive_warning=True,
            injection_suspected=False,
            history=[],
        )
    )
    assert llm_skip.payloads == []
    assert out.llm_used is False
    assert out.llm_status == "skipped_privacy"
    assert "ગોપનીયતા સૂચના" in out.assistant_message


# ---------------------------------------------------------------------------
# R-01: UPI VPA detection, email separation, ambiguity fail-closed, E2E spy
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "vpa",
    ["student@okaxis", "9876543210@ybl", "jay.thakar@oksbi"],
)
def test_r01_upi_vpa_redacted_and_distinguished_from_email(vpa: str) -> None:
    msg = f"Can refund go to {vpa} after I apply for MYSY scholarship?"
    res = sanitize_user_text(msg)
    assert res.contains_sensitive_data is True
    assert res.allow_external_processing is True
    assert vpa not in res.safe_message
    assert REDACTED_UPI in res.safe_message
    assert res.redacted_categories == ("upi",)
    assert "email" not in res.redacted_categories
    assert "phone" not in res.redacted_categories

    email_msg = "Send MYSY updates to student@example.edu please."
    res_email = sanitize_user_text(email_msg)
    assert res_email.redacted_categories == ("email",)
    assert REDACTED_EMAIL in res_email.safe_message
    assert REDACTED_UPI not in res_email.safe_message


@pytest.mark.parametrize(
    "ambiguous_upi_msg",
    [
        "My UPI is student@ for MYSY refund",
        "Use UPI @ybl for scholarship payment",
        "My UPI is student@okaxis",
    ],
)
def test_r01_ambiguous_or_bare_upi_fails_closed(ambiguous_upi_msg: str) -> None:
    res = sanitize_user_text(ambiguous_upi_msg)
    assert res.contains_sensitive_data is True
    assert res.allow_external_processing is False
    assert res.safe_message == STORED_UNSAFE_NOTICE
    assert res.stored_message == STORED_UNSAFE_NOTICE


def test_r01_end_to_end_upi_never_reaches_retrieval_llm_db_or_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    service, conv_mgr, retrieval_spy, _elig_spy, llm_spy = _build_service()
    vpa = "jay.thakar@oksbi"
    raw_message = f"My refund UPI is {vpa}. What documents do I need for MYSY scholarship?"

    caplog.set_level(logging.INFO, logger="app.services.assistant_service")
    resp = asyncio.run(
        service.chat(
            owner_session_hash="hash_owner_1",
            request=AssistantChatRequest(message=raw_message),
        )
    )

    assert len(retrieval_spy.queries) == 1
    assert vpa not in retrieval_spy.queries[0]
    assert REDACTED_UPI in retrieval_spy.queries[0]

    assert len(llm_spy.payloads) == 1
    assert vpa not in llm_spy.payloads[0]
    assert REDACTED_UPI in llm_spy.payloads[0]

    saved = conv_mgr.saved_turns[0]
    assert vpa not in saved["user_message"]
    assert REDACTED_UPI in saved["user_message"]
    assert saved["merged_context"] == {}

    log_text = " ".join(
        rec.getMessage() + str(getattr(rec, "extra_data", "")) for rec in caplog.records
    )
    assert vpa not in log_text
    assert raw_message not in log_text
    assert resp.llm_used is True


# ---------------------------------------------------------------------------
# R-02: Sanitize COMPLETE history BEFORE 400-char truncation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("secret_value", "expected_fragment", "role"),
    [
        ("1234 5678 9012", "1234", "user"),
        ("ABCDE1234F", "ABCDE", "assistant"),
        ("jay.thakar@oksbi", "jay.thakar", "user"),
        ("AIzaSyFakeTestKey1234567890", "AIzaSy", "assistant"),
    ],
)
def test_r02_history_redacted_before_400_char_truncation_service_and_composer(
    secret_value: str,
    expected_fragment: str,
    role: str,
) -> None:
    # Place secret straddling index 400 so naive [:400] slicing would break detection.
    prefix = "Scholarship query context " + ("a" * 370)
    assert len(prefix) < 400 < len(prefix) + len(secret_value)
    dirty_text = f"{prefix}{secret_value} trailing scholarship text"

    # Direct redact_history_entries check
    cleaned = redact_history_entries([{"role": role, "content": dirty_text}], max_chars=400)
    assert len(cleaned[0]["content"]) <= 400
    assert secret_value not in cleaned[0]["content"]
    assert expected_fragment not in cleaned[0]["content"]

    # End-to-end through ScholarshipAssistantService.chat()
    prior = [SimpleNamespace(role=role, content=dirty_text)]
    service, _conv_mgr, _ret_spy, _elig_spy, llm_spy = _build_service(prior_messages=prior)
    asyncio.run(
        service.chat(
            owner_session_hash="hash_owner_1",
            request=AssistantChatRequest(message="What documents are required for MYSY?"),
        )
    )
    assert len(llm_spy.payloads) == 1
    assert secret_value not in llm_spy.payloads[0]
    assert expected_fragment not in llm_spy.payloads[0]

    # Direct compose_response() path
    direct_llm = _SpyLLMProvider()
    asyncio.run(
        compose_response(
            llm_provider=direct_llm,
            user_message="What documents are required for MYSY?",
            intent=AssistantIntent.DOCUMENT_GUIDANCE,
            language=Language.EN,
            schemes=[],
            evidence=[_sample_evidence()],
            eligibility_results=[],
            document_guidance=[],
            sensitive_warning=False,
            injection_suspected=False,
            history=[{"role": role, "content": dirty_text}],
        )
    )
    assert len(direct_llm.payloads) == 1
    assert secret_value not in direct_llm.payloads[0]
    assert expected_fragment not in direct_llm.payloads[0]


# ---------------------------------------------------------------------------
# R-03: Reduce false positives on informational questions without weakening checks
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "safe_question",
    [
        "Do I need a password to create an account on Digital Gujarat?",
        "My income is 200000 and is bank passbook required for MYSY?",
        "Do I need an OTP to log in to Digital Gujarat?",
    ],
)
def test_r03_informational_questions_allowed(safe_question: str) -> None:
    res = sanitize_user_text(safe_question)
    assert res.contains_sensitive_data is False
    assert res.allow_external_processing is True
    assert res.safe_message == safe_question


@pytest.mark.parametrize(
    "unsafe_disclosure",
    [
        "Do I need a password? Mine is hunter2",
        "Is my password Hunter2026?",
        "What is my password for Digital Gujarat?",
        "Do I need OTP 483920?",
        "Is CVV required for fee payment?",
        "My income is 200000 and bank account is 12345678",
        "Is bank passbook required for my account 123456?",
    ],
)
def test_r03_actual_or_ambiguous_disclosures_still_fail_closed(unsafe_disclosure: str) -> None:
    res = sanitize_user_text(unsafe_disclosure)
    assert res.contains_sensitive_data is True
    assert res.allow_external_processing is False
    assert res.safe_message == STORED_UNSAFE_NOTICE


# ---------------------------------------------------------------------------
# R-04: Accurate redaction category ordering for overlapping numeric formats
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw_text", "expected_categories", "expected_placeholder"),
    [
        ("Reach me at +919876543210 about MYSY scholarship", ("phone",), REDACTED_PHONE),
        ("Reach me at +91 98765 43210 about MYSY scholarship", ("phone",), REDACTED_PHONE),
        ("Reach me at 9876543210 about MYSY scholarship", ("phone",), REDACTED_PHONE),
        ("Card 4111-1111-1111-1111 for MYSY scholarship query", ("card",), REDACTED_CARD),
        ("Card 4111111111111111 for MYSY scholarship query", ("card",), REDACTED_CARD),
        (
            "Account 12345678901234 for MYSY scholarship query",
            ("bank_account",),
            REDACTED_BANK_ACCOUNT,
        ),
        (
            "Account 0123456789 for MYSY scholarship query",
            ("bank_account",),
            REDACTED_BANK_ACCOUNT,
        ),
        ("ID 1234 5678 9012 for MYSY scholarship query", ("aadhaar",), REDACTED_AADHAAR),
        ("Refund 9876543210@ybl for MYSY scholarship query", ("upi",), REDACTED_UPI),
        ("Mail student@example.edu for MYSY scholarship query", ("email",), REDACTED_EMAIL),
    ],
)
def test_r04_redaction_category_ordering(
    raw_text: str,
    expected_categories: tuple[str, ...],
    expected_placeholder: str,
) -> None:
    res = sanitize_user_text(raw_text)
    assert res.contains_sensitive_data is True
    assert res.allow_external_processing is True
    assert res.redacted_categories == expected_categories
    assert expected_placeholder in res.safe_message
