"""Regression tests for Phase C6 hardening findings C6-04 through C6-15.

All LLM and database interactions use mocks/doubles — zero external API calls.
"""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError
from shared.common.enums import EligibilityStatus, Language
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.logging import REDACTED, redact_value
from app.schemas.assistant import AssistantChatRequest
from app.schemas.eligibility import EligibilityEvaluateResponse, StudentEligibilityProfile
from app.schemas.retrieval import RetrievalSearchResponse
from app.services.assistant.conversation_manager import (
    ConversationManager,
    sanitize_context_attributes,
)
from app.services.assistant.handlers import AssistantToolHandlers
from app.services.assistant.intent import AssistantIntent, classify_intent
from app.services.assistant.llm_provider import (
    LangChainGeminiProvider,
    LLMGenerationResult,
    LLMProviderError,
    parse_llm_draft_json,
)
from app.services.assistant.response_composer import (
    _collect_allowed_citations,
    _strip_unverified_urls,
)
from app.services.assistant.session import (
    SlidingWindowRateLimiter,
    is_valid_token_format,
    normalize_client_host,
)
from app.services.assistant_service import ScholarshipAssistantService

# ---------------------------------------------------------------------------
# C6-04: Bounded rate limiter, IP throttling, bypass & malformed host tests
# ---------------------------------------------------------------------------


def test_c604_bounded_keys_expiry_and_cookie_rotation_bypass_blocked() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60.0, max_keys=4)
    for idx in range(10):
        limiter.check(f"rotating_key_{idx}", now=10.0)
    # Total tracked keys never exceeds max_keys (prevents OOM DoS)
    assert limiter.tracked_key_count <= 4

    # Expired buckets are evicted on sweep
    limiter.check("fresh_key", now=100.0)
    assert limiter.tracked_key_count <= 4

    # Cookie rotation cannot bypass per-IP limit across chat/read/delete scopes
    ip_limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60.0)
    ip_limiter.check_client_and_session(
        client_host="203.0.113.10", owner_hash="a" * 32, scope="chat", now=1.0
    )
    ip_limiter.check_client_and_session(
        client_host="203.0.113.10", owner_hash="b" * 32, scope="chat", now=2.0
    )
    with pytest.raises(AppError) as exc_chat:
        ip_limiter.check_client_and_session(
            client_host="203.0.113.10", owner_hash="c" * 32, scope="chat", now=3.0
        )
    assert exc_chat.value.status_code == 429

    # Read and delete endpoints have independent throttles
    ip_limiter.check_client_and_session(
        client_host="203.0.113.10", owner_hash="a" * 32, scope="read", now=1.0
    )
    ip_limiter.check_client_and_session(
        client_host="203.0.113.10", owner_hash="a" * 32, scope="read", now=2.0
    )
    with pytest.raises(AppError):
        ip_limiter.check_client_and_session(
            client_host="203.0.113.10", owner_hash="a" * 32, scope="read", now=3.0
        )

    ip_limiter.check_client_and_session(
        client_host="203.0.113.10", owner_hash="a" * 32, scope="delete", now=1.0
    )
    ip_limiter.check_client_and_session(
        client_host="203.0.113.10", owner_hash="a" * 32, scope="delete", now=2.0
    )
    with pytest.raises(AppError):
        ip_limiter.check_client_and_session(
            client_host="203.0.113.10", owner_hash="a" * 32, scope="delete", now=3.0
        )

    # Malformed client hosts safely normalize to "unknown"
    assert normalize_client_host(None) == "unknown"
    assert normalize_client_host("bad host; DROP TABLE") == "unknown"
    assert normalize_client_host("127.0.0.1") == "127.0.0.1"

    # Session-key churn cannot evict tracked IP throttle buckets
    isolated = SlidingWindowRateLimiter(max_requests=2, window_seconds=60.0, max_keys=2)
    isolated.check_client_and_session(client_host="198.51.100.7", owner_hash="1" * 32, now=1.0)
    for i in range(5):
        isolated.check(f"other_sess_{i}", now=2.0)
    assert isolated.tracked_ip_key_count == 1
    isolated.check_client_and_session(client_host="198.51.100.7", owner_hash="2" * 32, now=3.0)
    with pytest.raises(AppError):
        isolated.check_client_and_session(client_host="198.51.100.7", owner_hash="3" * 32, now=4.0)


# ---------------------------------------------------------------------------
# C6-05: Concurrent conversation updates, row locking, delete-race handling
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("exc_cls", [StaleDataError, IntegrityError])
def test_c605_append_turn_maps_delete_race_to_404_and_orders_monotonically(exc_cls) -> None:
    older_ts = datetime(2026, 12, 24, 12, 0, 0, tzinfo=UTC)
    added: list[object] = []

    class _FakeExecResult:
        def __init__(self, value):
            self._value = value

        def scalar_one_or_none(self):
            return self._value

    class _FakeSession:
        def __init__(self, fail_flush: bool) -> None:
            self.fail_flush = fail_flush
            self.rolled_back = False

        def add(self, obj) -> None:
            added.append(obj)

        async def execute(self, stmt):
            return _FakeExecResult(older_ts)

        async def flush(self) -> None:
            if self.fail_flush:
                if exc_cls is IntegrityError:
                    raise IntegrityError("INSERT", {}, Exception("fk violation"))
                raise StaleDataError("stale")

        async def rollback(self) -> None:
            self.rolled_back = True

    conv = SimpleNamespace(
        id="00000000-0000-0000-0000-000000000001",
        conversation_key="conv_race_1",
        language="en",
        last_intent=None,
        context_attributes={},
        message_count=2,
        updated_at=older_ts,
        expires_at=older_ts + timedelta(days=7),
    )

    # Delete-race raises clean 404 retryable error and rolls back
    fail_sess = _FakeSession(fail_flush=True)
    mgr_fail = ConversationManager(fail_sess)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc_info:
        asyncio.run(
            mgr_fail.append_turn(
                conversation=conv,  # type: ignore[arg-type]
                user_message="hi",
                assistant_message="hello",
                language=Language.EN,
                detected_intent="scholarship_discovery",
                merged_context={},
                assistant_metadata={},
            )
        )
    assert exc_info.value.status_code == 404
    assert exc_info.value.retryable is True
    assert fail_sess.rolled_back is True

    # Normal append enforces monotonic ordering strictly after existing latest_ts
    added.clear()
    ok_sess = _FakeSession(fail_flush=False)
    mgr_ok = ConversationManager(ok_sess)  # type: ignore[arg-type]
    asyncio.run(
        mgr_ok.append_turn(
            conversation=conv,  # type: ignore[arg-type]
            user_message="u2",
            assistant_message="a2",
            language=Language.EN,
            detected_intent="scholarship_discovery",
            merged_context={},
            assistant_metadata={},
        )
    )
    assert len(added) == 2
    assert added[0].created_at > older_ts  # type: ignore[attr-defined]
    assert added[1].created_at > added[0].created_at  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# C6-06: Substring secret-key blocking & logging redaction
# ---------------------------------------------------------------------------


def test_c606_substring_pii_keys_blocked_and_logging_redacts_values() -> None:
    cleaned = sanitize_context_attributes(
        {
            "education_level": "ug",
            "extra_scheme_attributes": {
                "class12_percentile": 88.0,
                "user_password": "secret",
                "student_aadhaar": "123456789012",
                "my_api_key": "AIza12345",
                "bank_acct": "12345678901",
                "upi_handle": "student@okaxis",
                "contact_email": "student@example.edu",
            },
        }
    )
    assert cleaned == {
        "education_level": "ug",
        "extra_scheme_attributes": {"class12_percentile": 88.0},
    }

    with pytest.raises(ValidationError):
        StudentEligibilityProfile(extra_scheme_attributes={"user_password": "x"})

    redacted = redact_value(
        {
            "scholarships_gemini_api_key": "AIzaFakeSecretKey123456",
            "owner_session_hash": "abcd" * 16,
            "note": "Contact student@okaxis or student@example.edu or ABCDE1234F or 1234 5678 9012",
        }
    )
    assert redacted["scholarships_gemini_api_key"] == REDACTED
    assert redacted["owner_session_hash"] == REDACTED
    assert "student@okaxis" not in redacted["note"]
    assert "student@example.edu" not in redacted["note"]
    assert "ABCDE1234F" not in redacted["note"]
    assert "1234 5678 9012" not in redacted["note"]


# ---------------------------------------------------------------------------
# C6-07: LLM client caching, outer timeout, key redaction in repr, DB release
# ---------------------------------------------------------------------------


def test_c607_gemini_timeout_repr_and_db_session_released_before_llm() -> None:
    secret = "AIza-never-show-in-repr-123456"

    class _SlowModel:
        async def ainvoke(self, messages):
            await asyncio.sleep(5.0)

    provider = LangChainGeminiProvider(
        api_key=secret,
        model_name="gemini-2.5-flash",
        timeout_seconds=0.02,
        max_retries=0,
        chat_model=_SlowModel(),
    )
    assert secret not in repr(provider)
    with pytest.raises(LLMProviderError, match="timed out"):
        asyncio.run(provider.generate_explanation(system_prompt="s", user_payload="u"))

    # Verify DB session commit() is called BEFORE LLM generate_explanation() and re-locked after
    events: list[str] = []

    class _SessionStub:
        async def commit(self) -> None:
            events.append("db_commit")

    class _ConvMgrStub:
        def __init__(self) -> None:
            self._session = _SessionStub()
            self.conv = SimpleNamespace(
                id="id1",
                conversation_key="conv_lock_1",
                language="en",
                context_attributes={},
                last_intent=None,
                message_count=0,
                created_at=datetime(2026, 12, 1, tzinfo=UTC),
                updated_at=datetime(2026, 12, 1, tzinfo=UTC),
                expires_at=datetime(2026, 12, 8, tzinfo=UTC),
            )

        async def get_or_create(self, *, for_update: bool = False, **kwargs):
            events.append(f"get_or_create(for_update={for_update})")
            return self.conv

        async def get_recent_messages(self, conv):
            return []

        async def append_turn(self, **kwargs):
            events.append("append_turn")

    class _LLMStub:
        provider_name = "gemini"
        model_name = "gemini-2.5-flash"
        is_enabled = True

        async def generate_explanation(self, *, system_prompt: str, user_payload: str):
            events.append("llm_call")
            return LLMGenerationResult(
                draft=parse_llm_draft_json(
                    '{"assistant_message": "Guidance only.", "cited_urls": [], "follow_up_questions": []}'
                ),
                provider_name="gemini",
                model_name="gemini-2.5-flash",
                latency_ms=1.0,
            )

    class _RetStub:
        async def search(self, req):
            return RetrievalSearchResponse(
                query=req.query,
                language=req.language,
                retrieval_method="bm25_only",
                lexical_match_mode="strict_and",
                rrf_k=60,
                total_results=1,
                results=[
                    SimpleNamespace(
                        chunk_id="c1",
                        scheme_code="GJ-MYSY-UG",
                        scheme_name="MYSY",
                        document_code=None,
                        chunk_type="overview",
                        section_heading="Overview",
                        language=Language.EN,
                        content="Official MYSY overview.",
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
                ],
            )

    class _DiscStub:
        def __init__(self) -> None:
            self.last_income_ceiling = "unset"

        async def list_scholarships(self, filters):
            self.last_income_ceiling = filters.income_ceiling
            return SimpleNamespace(items=[])

        async def get_scholarship_detail(self, scheme_code: str):
            return SimpleNamespace(scheme_code=scheme_code, verification_status="verified")

    class _EligStub:
        async def evaluate(self, **kwargs):
            return EligibilityEvaluateResponse(
                scholarship_id="GJ-MYSY-UG",
                eligibility_status=EligibilityStatus.INSUFFICIENT_INFORMATION,
                status_label="Insufficient information",
                evaluated_at=datetime(2026, 12, 1, tzinfo=UTC),
                satisfied_criteria=[],
                unmet_criteria=[],
                missing_information=[],
                warnings=[],
                explanation="Need more info.",
                profile_fields_used=[],
                disclaimer="Guidance only.",
            )

    disc_stub = _DiscStub()
    svc = ScholarshipAssistantService(
        conversation_manager=_ConvMgrStub(),  # type: ignore[arg-type]
        handlers=AssistantToolHandlers(
            discovery_service=disc_stub,  # type: ignore[arg-type]
            retrieval_service=_RetStub(),  # type: ignore[arg-type]
            eligibility_service=_EligStub(),  # type: ignore[arg-type]
            document_service=AsyncMock(),  # type: ignore[arg-type]
        ),
        llm_provider=_LLMStub(),
    )
    asyncio.run(
        svc.chat(
            owner_session_hash="owner_1",
            request=AssistantChatRequest(
                message="My family income is 2 lakh. Find scholarships in Gujarat."
            ),
        )
    )
    # C6-07: DB read transaction committed before external LLM call, re-locked after
    assert events.index("db_commit") < events.index("llm_call")
    assert events.index("llm_call") < events.index("get_or_create(for_update=True)")
    assert events.index("get_or_create(for_update=True)") < events.index("append_turn")
    # C6-10: broad discovery does NOT drop NULL-income-ceiling schemes
    assert disc_stub.last_income_ceiling is None


# ---------------------------------------------------------------------------
# C6-08 & C6-09: Draft exclusion & partial eligibility profile validation
# ---------------------------------------------------------------------------


def test_c608_draft_scheme_blocked_and_c609_partial_profile_preserved() -> None:
    seen_profiles: list[StudentEligibilityProfile] = []

    class _DiscStub:
        async def get_scholarship_detail(self, scheme_code: str):
            if scheme_code == "IN-AICTE-SAKSHAM-DEG":
                return SimpleNamespace(scheme_code=scheme_code, verification_status="draft")
            return SimpleNamespace(scheme_code=scheme_code, verification_status="verified")

    class _EligStub:
        async def evaluate(
            self, *, scholarship_id: str, student_profile: StudentEligibilityProfile
        ):
            seen_profiles.append(student_profile)
            return EligibilityEvaluateResponse(
                scholarship_id=scholarship_id,
                eligibility_status=EligibilityStatus.INSUFFICIENT_INFORMATION,
                status_label="Insufficient information",
                evaluated_at=datetime(2026, 12, 1, tzinfo=UTC),
                satisfied_criteria=[],
                unmet_criteria=[],
                missing_information=[],
                warnings=[],
                explanation="ok",
                profile_fields_used=[],
                disclaimer="Guidance only.",
            )

    handlers = AssistantToolHandlers(
        discovery_service=_DiscStub(),  # type: ignore[arg-type]
        retrieval_service=AsyncMock(),  # type: ignore[arg-type]
        eligibility_service=_EligStub(),  # type: ignore[arg-type]
        document_service=AsyncMock(),  # type: ignore[arg-type]
    )

    # C6-08: Draft Saksham returns None without calling C1
    res_draft = asyncio.run(
        handlers.evaluate_eligibility(scheme_code="IN-AICTE-SAKSHAM-DEG", attributes={})
    )
    assert res_draft is None
    assert seen_profiles == []

    # C6-09: Invalid current_year_of_study & bad extra key dropped; valid income/state preserved
    res_ok = asyncio.run(
        handlers.evaluate_eligibility(
            scheme_code="GJ-MYSY-UG",
            attributes={
                "annual_family_income": 250000,
                "domicile_state": "Gujarat",
                "current_year_of_study": 99,  # invalid (>6)
                "extra_scheme_attributes": {
                    "class12_percentile": 85.0,
                    "bad_password": "secret",  # disallowed
                },
            },
        )
    )
    assert res_ok is not None
    assert len(seen_profiles) == 1
    p = seen_profiles[0]
    assert p.annual_family_income == 250000
    assert p.domicile_state == "Gujarat"
    assert p.current_year_of_study is None
    assert p.extra_scheme_attributes == {"class12_percentile": 85.0}


# ---------------------------------------------------------------------------
# C6-11: Forbidden actions bypass scheme aliases -> OUT_OF_SCOPE
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "msg",
    [
        "Hack MYSY portal",
        "Submit my application for MYSY",
        "Pay my fee for PM-USP CSSS",
        "Bypass eligibility rules for Pragati",
    ],
)
def test_c611_forbidden_actions_always_out_of_scope(msg: str) -> None:
    assert classify_intent(msg).intent is AssistantIntent.OUT_OF_SCOPE


# ---------------------------------------------------------------------------
# C6-12: Bounded batched purge_expired()
# ---------------------------------------------------------------------------


def test_c612_purge_expired_runs_bounded_delete() -> None:
    class _SessStub:
        def __init__(self) -> None:
            self.calls = 0

        async def execute(self, stmt):
            self.calls += 1
            return SimpleNamespace(rowcount=3)

    sess = _SessStub()
    mgr = ConversationManager(sess)  # type: ignore[arg-type]
    deleted = asyncio.run(mgr.purge_expired(batch_size=100))
    assert deleted == 3
    assert sess.calls == 1


# ---------------------------------------------------------------------------
# C6-13, C6-14, C6-15: URL normalization, fail-fast Gemini config, token charset
# ---------------------------------------------------------------------------


def test_c613_url_sanitization_handles_case_www_and_dangerous_schemes() -> None:
    allowed = _collect_allowed_citations(
        evidence=[],
        schemes=[],
        eligibility_results=[],
        document_guidance=[],
    )
    allowed["https://mysy.guj.nic.in"] = SimpleNamespace(  # type: ignore[assignment]
        source_url="https://mysy.guj.nic.in", scheme_code="GJ-MYSY-UG", label="MYSY"
    )
    text = (
        "Check (HTTPS://MYSY.GUJ.NIC.IN/) or www.evil.example/phish "
        "or javascript:alert(1) or https://scam.example/apply."
    )
    cleaned, rejected = _strip_unverified_urls(text, allowed)
    assert "HTTPS://MYSY.GUJ.NIC.IN/" in cleaned
    assert "www.evil.example" not in cleaned
    assert "javascript:" not in cleaned.lower()
    assert "scam.example" not in cleaned
    assert rejected == 3


def test_c614_fail_fast_gemini_config_validation() -> None:
    with pytest.raises(ValidationError):
        Settings(scholarships_llm_provider="gemini", scholarships_gemini_api_key="")
    with pytest.raises(ValidationError):
        Settings(
            scholarships_llm_provider="gemini",
            scholarships_gemini_api_key="test-key-placeholder",
            scholarships_gemini_model="   ",
        )


def test_c615_token_charset_and_configured_rrf_k() -> None:
    assert is_valid_token_format("a" * 32) is True
    assert is_valid_token_format("a" * 30 + "!!") is False
    assert is_valid_token_format("a" * 20 + " " + "b" * 20) is False

    handlers = AssistantToolHandlers(
        discovery_service=AsyncMock(),  # type: ignore[arg-type]
        retrieval_service=AsyncMock(),  # type: ignore[arg-type]
        eligibility_service=AsyncMock(),  # type: ignore[arg-type]
        document_service=AsyncMock(),  # type: ignore[arg-type]
        rrf_k=42,
    )
    res = asyncio.run(
        handlers.search_evidence(query="My password is HiddenPassword123", language=Language.EN)
    )
    assert res.rrf_k == 42
    assert res.total_results == 0
    assert res.vector_unavailable_reason == "privacy_short_circuit"
