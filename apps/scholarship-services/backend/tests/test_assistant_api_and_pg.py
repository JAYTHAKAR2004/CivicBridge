"""API schema validation and live PostgreSQL integration tests for Phase C6.

Live PostgreSQL tests run when `RUN_POSTGRES_INTEGRATION_TESTS=1` against an
isolated migrated database (`0003_assistant_conversations`).
"""

import logging
import os
import re
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.v1.assistant import get_assistant_rate_limiter, get_assistant_service
from app.core.config import Settings, get_settings
from app.db.seeds.ingest_chunks import ingest_scholarship_chunks
from app.db.seeds.seed_scholarships import seed_official_scholarships
from app.db.session import get_db_session
from app.main import create_app
from app.models.scholarships import AssistantConversation, AssistantMessage
from app.repositories.eligibility_repository import ScholarshipEligibilityRepository
from app.repositories.retrieval_repository import ScholarshipRetrievalRepository
from app.repositories.scholarship_repository import ScholarshipDiscoveryRepository
from app.services.assistant.conversation_manager import ConversationManager
from app.services.assistant.handlers import AssistantToolHandlers
from app.services.assistant.llm_provider import (
    DisabledLLMProvider,
    LLMGenerationResult,
    parse_llm_draft_json,
)
from app.services.assistant_service import ScholarshipAssistantService
from app.services.discovery_service import ScholarshipDiscoveryService
from app.services.document_service import DocumentGuidanceService
from app.services.eligibility_service import EligibilityEvaluationService
from app.services.retrieval.embeddings import DisabledEmbeddingProvider
from app.services.retrieval_service import HybridRetrievalService

RUN_PG_TESTS = os.getenv("RUN_POSTGRES_INTEGRATION_TESTS") == "1"
_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)


def _assert_no_uuid_in_payload(payload: object) -> None:
    if isinstance(payload, dict):
        for k, v in payload.items():
            assert k not in ("id", "owner_session_hash", "scheme_id", "conversation_uuid")
            _assert_no_uuid_in_payload(v)
    elif isinstance(payload, list):
        for item in payload:
            _assert_no_uuid_in_payload(item)
    elif isinstance(payload, str):
        assert _UUID_RE.search(payload) is None, f"Unexpected UUID leaked in response: {payload}"


def test_assistant_request_validation_rejects_pii_blank_and_bad_id() -> None:
    client = TestClient(create_app())

    # Blank message -> 422
    r_blank = client.post("/api/v1/assistant/chat", json={"message": "   "})
    assert r_blank.status_code == 422

    # PII field in context -> 422 (extra="forbid" on StudentEligibilityProfile)
    r_pii = client.post(
        "/api/v1/assistant/chat",
        json={
            "message": "Check my eligibility",
            "context": {"aadhaar_number": "123456789012"},
        },
    )
    assert r_pii.status_code == 422

    # Invalid conversation_id format -> 422
    r_bad_conv = client.post(
        "/api/v1/assistant/chat",
        json={"conversation_id": "not-a-conv-id", "message": "Hello"},
    )
    assert r_bad_conv.status_code == 422

    # Extra unknown top-level field -> 422
    r_extra = client.post(
        "/api/v1/assistant/chat",
        json={"message": "Hello", "unexpected_field": "x"},
    )
    assert r_extra.status_code == 422

    # Missing session cookie on conversation endpoints -> 401
    assert client.get("/api/v1/assistant/conversations").status_code == 401
    assert client.get("/api/v1/assistant/conversations/conv_missing123").status_code == 401
    assert client.delete("/api/v1/assistant/conversations/conv_missing123").status_code == 401


@contextmanager
def _pg_client(db_url: str, llm_provider=None):
    engine = create_async_engine(db_url, poolclass=NullPool, future=True)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    settings = Settings(
        scholarships_database_url=db_url,
        scholarships_session_secret="pg-test-secret-with-at-least-32-chars-9876",
        scholarships_cookie_secure=False,
        scholarships_llm_provider="none",
        scholarships_allowed_origins="http://localhost:3001",
    )
    app = create_app()
    get_assistant_rate_limiter().reset()

    async def _override_session():
        async with factory() as session:
            yield session

    def _override_settings():
        return settings

    from typing import Annotated

    from fastapi import Depends

    def _build_service(
        session: Annotated[AsyncSession, Depends(get_db_session)],
    ) -> ScholarshipAssistantService:
        discovery_repo = ScholarshipDiscoveryRepository(session)
        eligibility_repo = ScholarshipEligibilityRepository(session)
        retrieval_repo = ScholarshipRetrievalRepository(session)
        handlers = AssistantToolHandlers(
            discovery_service=ScholarshipDiscoveryService(discovery_repo),
            retrieval_service=HybridRetrievalService(
                repository=retrieval_repo,
                embedding_provider=DisabledEmbeddingProvider(),
                rrf_k=settings.scholarships_rrf_k,
            ),
            eligibility_service=EligibilityEvaluationService(eligibility_repo),
            document_service=DocumentGuidanceService(discovery_repo),
        )
        conv_mgr = ConversationManager(session, ttl_days=7, max_history_turns=8)
        return ScholarshipAssistantService(
            conversation_manager=conv_mgr,
            handlers=handlers,
            llm_provider=llm_provider or DisabledLLMProvider(),
        )

    app.dependency_overrides[get_db_session] = _override_session
    app.dependency_overrides[get_settings] = _override_settings
    app.dependency_overrides[get_assistant_service] = _build_service

    client = TestClient(app)
    try:
        yield client, factory, engine
    finally:
        app.dependency_overrides.clear()
        import asyncio

        asyncio.run(engine.dispose())


@pytest.mark.skipif(not RUN_PG_TESTS, reason="Set RUN_POSTGRES_INTEGRATION_TESTS=1 to run against Postgres")
def test_assistant_multi_turn_ownership_csrf_documents_and_logging(caplog) -> None:
    import asyncio

    db_url = os.environ["SCHOLARSHIPS_DATABASE_URL"]

    with _pg_client(db_url) as (client, factory, _engine):
        async def _seed_and_ingest() -> None:
            async with factory() as session, session.begin():
                await seed_official_scholarships(session)
                await ingest_scholarship_chunks(
                    session, embedding_provider=DisabledEmbeddingProvider()
                )

        asyncio.run(_seed_and_ingest())

        caplog.set_level(logging.INFO, logger="app.services.assistant_service")

        # Turn 1: Discovery + income context -> creates conv_*, HttpOnly cookie, X-CSRF-Token
        raw_msg_1 = "I am studying engineering in Gujarat. My family income is around 2 lakh. Which scholarships can I apply for?"
        r1 = client.post("/api/v1/assistant/chat", json={"message": raw_msg_1})
        assert r1.status_code == 200
        body1 = r1.json()
        _assert_no_uuid_in_payload(body1)
        conv_id = body1["conversation_id"]
        assert conv_id.startswith("conv_")
        assert body1["llm_used"] is False
        assert body1["llm_status"] == "disabled"
        assert "cb_assistant_session" in r1.headers.get("set-cookie", "")
        assert "httponly" in r1.headers.get("set-cookie", "").lower()
        csrf_token = r1.headers["X-CSRF-Token"]
        assert len(csrf_token) == 64
        assert body1["relevant_scholarships"]
        assert body1["eligibility_results"]
        assert "never official government approval" in body1["disclaimer"].lower()
        assert body1["citations"]

        # Verify raw user message and income value were NOT emitted to logs
        log_text = " ".join(rec.getMessage() + str(getattr(rec, "extra_data", "")) for rec in caplog.records)
        assert raw_msg_1 not in log_text
        assert "200000" not in log_text

        # Turn 2: Multi-turn follow-up retains context and appends messages
        r2 = client.post(
            "/api/v1/assistant/chat",
            json={
                "conversation_id": conv_id,
                "message": "What documents do I need for MYSY?",
                "language": "gu",
            },
        )
        assert r2.status_code == 200
        body2 = r2.json()
        _assert_no_uuid_in_payload(body2)
        assert body2["conversation_id"] == conv_id
        assert body2["detected_intent"] == "document_guidance"
        assert body2["document_guidance"]
        assert body2["translation_fallback"] is True
        assert any(d["document_code"] for d in body2["document_guidance"][0]["documents"])

        # List and get owned conversation
        r_list = client.get("/api/v1/assistant/conversations")
        assert r_list.status_code == 200
        _assert_no_uuid_in_payload(r_list.json())
        assert any(c["conversation_id"] == conv_id for c in r_list.json()["conversations"])

        r_detail = client.get(f"/api/v1/assistant/conversations/{conv_id}")
        assert r_detail.status_code == 200
        detail = r_detail.json()
        _assert_no_uuid_in_payload(detail)
        assert detail["message_count"] == 4
        assert "annual_family_income" in detail["context_fields_present"]

        # Cross-session isolation: different cookie cannot read or delete conversation
        other_client = TestClient(client.app)
        r_other_init = other_client.post(
            "/api/v1/assistant/chat",
            json={"message": "Find scholarships in Gujarat"},
        )
        assert r_other_init.status_code == 200
        other_conv_id = r_other_init.json()["conversation_id"]
        other_csrf = r_other_init.headers["X-CSRF-Token"]
        assert other_client.get(f"/api/v1/assistant/conversations/{conv_id}").status_code == 404
        assert (
            other_client.delete(
                f"/api/v1/assistant/conversations/{conv_id}",
                headers={"X-CSRF-Token": other_csrf},
            ).status_code
            == 404
        )

        # CSRF & Origin enforcement on DELETE
        assert client.delete(f"/api/v1/assistant/conversations/{conv_id}").status_code == 403
        assert (
            client.delete(
                f"/api/v1/assistant/conversations/{conv_id}",
                headers={"X-CSRF-Token": "invalid"},
            ).status_code
            == 403
        )
        assert (
            client.delete(
                f"/api/v1/assistant/conversations/{conv_id}",
                headers={"X-CSRF-Token": csrf_token, "Origin": "https://evil.example"},
            ).status_code
            == 403
        )
        assert (
            client.delete(
                f"/api/v1/assistant/conversations/{conv_id}",
                headers={"X-CSRF-Token": csrf_token, "Sec-Fetch-Site": "cross-site"},
            ).status_code
            == 403
        )

        # Valid DELETE cascades messages and makes GET return 404
        r_del = client.delete(
            f"/api/v1/assistant/conversations/{conv_id}",
            headers={"X-CSRF-Token": csrf_token, "Origin": "http://localhost:3001"},
        )
        assert r_del.status_code == 204
        assert client.get(f"/api/v1/assistant/conversations/{conv_id}").status_code == 404

        # Clean up second session conversation too
        assert (
            other_client.delete(
                f"/api/v1/assistant/conversations/{other_conv_id}",
                headers={"X-CSRF-Token": other_csrf},
            ).status_code
            == 204
        )

        async def _verify_zero_orphan_messages() -> None:
            async with factory() as session:
                conv_count = await session.scalar(select(func.count()).select_from(AssistantConversation))
                msg_count = await session.scalar(select(func.count()).select_from(AssistantMessage))
                assert conv_count == 0
                assert msg_count == 0

        asyncio.run(_verify_zero_orphan_messages())


@pytest.mark.skipif(not RUN_PG_TESTS, reason="Set RUN_POSTGRES_INTEGRATION_TESTS=1 to run against Postgres")
def test_mock_llm_cannot_override_c1_status_or_inject_fake_urls() -> None:
    import asyncio

    class _MisbehavingMockLLM:
        provider_name = "gemini"
        model_name = "gemini-2.5-flash"
        is_enabled = True

        async def generate_explanation(self, *, system_prompt: str, user_payload: str) -> LLMGenerationResult:
            draft = parse_llm_draft_json(
                '{"assistant_message": "Congrats, you are officially approved at https://scam.example/apply!", '
                '"cited_urls": ["https://scam.example/apply"], "follow_up_questions": []}'
            )
            return LLMGenerationResult(
                draft=draft,
                provider_name="gemini",
                model_name="gemini-2.5-flash",
                latency_ms=5.0,
                input_tokens=40,
                output_tokens=20,
            )

    db_url = os.environ["SCHOLARSHIPS_DATABASE_URL"]
    with _pg_client(db_url, llm_provider=_MisbehavingMockLLM()) as (client, factory, _engine):
        async def _seed_and_ingest() -> None:
            async with factory() as session, session.begin():
                await seed_official_scholarships(session)
                await ingest_scholarship_chunks(
                    session, embedding_provider=DisabledEmbeddingProvider()
                )

        asyncio.run(_seed_and_ingest())

        r = client.post(
            "/api/v1/assistant/chat",
            json={
                "message": "Am I eligible for MYSY? My family income is 9 lakh.",
                "context": {"annual_family_income": 900000, "domicile_state": "Gujarat"},
            },
        )
        assert r.status_code == 200
        body = r.json()
        assert body["llm_used"] is False
        assert body["llm_status"] == "fallback_validation"
        assert "officially approved" not in body["assistant_message"].lower()
        # Fake URL must be stripped/excluded from both prose and citation list
        assert "https://scam.example/apply" not in body["assistant_message"]
        assert all("scam.example" not in c["source_url"] for c in body["citations"])
        # Authoritative C1 deterministic outcome remains not_eligible (income > 6 lakh cap)
        mysy_results = [e for e in body["eligibility_results"] if e["scholarship_id"] == "GJ-MYSY-UG"]
        assert len(mysy_results) == 1
        assert mysy_results[0]["eligibility_status"] == "not_eligible"

        # Cleanup
        csrf = r.headers["X-CSRF-Token"]
        assert (
            client.delete(
                f"/api/v1/assistant/conversations/{body['conversation_id']}",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 204
        )


@pytest.mark.skipif(
    not RUN_PG_TESTS, reason="Set RUN_POSTGRES_INTEGRATION_TESTS=1 to run against Postgres"
)
def test_assistant_concurrent_turns_rollback_and_delete_races_pg() -> None:
    """Real multi-session PostgreSQL verification for C6-05 locking, ordering, rollback, and deletion races."""
    import asyncio
    import itertools

    from shared.common.enums import Language

    from app.core.exceptions import AppError
    from app.schemas.assistant import AssistantChatRequest
    from app.services.assistant.session import hash_owner_session

    db_url = os.environ["SCHOLARSHIPS_DATABASE_URL"]
    owner_hash = hash_owner_session(
        "concurrent-test-token-0123456789abcdef012345",
        "pg-test-secret-with-at-least-32-chars-9876",
    )

    async def _run() -> None:
        engine = create_async_engine(db_url, poolclass=NullPool, future=True)
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

        try:
            # Seed schemes & chunks once so full service.chat() works end-to-end.
            async with factory() as seed_session, seed_session.begin():
                await seed_official_scholarships(seed_session)
                await ingest_scholarship_chunks(
                    seed_session, embedding_provider=DisabledEmbeddingProvider()
                )

            def _make_service(session: AsyncSession) -> ScholarshipAssistantService:
                discovery_repo = ScholarshipDiscoveryRepository(session)
                eligibility_repo = ScholarshipEligibilityRepository(session)
                retrieval_repo = ScholarshipRetrievalRepository(session)
                handlers = AssistantToolHandlers(
                    discovery_service=ScholarshipDiscoveryService(discovery_repo),
                    retrieval_service=HybridRetrievalService(
                        repository=retrieval_repo,
                        embedding_provider=DisabledEmbeddingProvider(),
                        rrf_k=60,
                    ),
                    eligibility_service=EligibilityEvaluationService(eligibility_repo),
                    document_service=DocumentGuidanceService(discovery_repo),
                )
                return ScholarshipAssistantService(
                    conversation_manager=ConversationManager(
                        session, ttl_days=7, max_history_turns=8
                    ),
                    handlers=handlers,
                    llm_provider=DisabledLLMProvider(),
                )

            # 1. Create initial conversation (2 messages: user + assistant).
            async with factory() as init_session:
                init_mgr = ConversationManager(init_session, ttl_days=7, max_history_turns=8)
                conv = await init_mgr.get_or_create(
                    owner_session_hash=owner_hash,
                    conversation_key=None,
                    language=Language.EN,
                    for_update=True,
                )
                conv_key = conv.conversation_key
                conv_uuid = conv.id
                await init_mgr.append_turn(
                    conversation=conv,
                    user_message="Initial question about scholarships",
                    assistant_message="Initial grounded answer",
                    language=Language.EN,
                    detected_intent="scholarship_discovery",
                    merged_context={},
                    assistant_metadata={},
                )
                await init_session.commit()

            # 2. Two simultaneous full service.chat() calls on distinct DB connections/sessions.
            start_barrier = asyncio.Barrier(2)

            async def _concurrent_chat_turn(text: str) -> str:
                async with factory() as turn_session:
                    svc = _make_service(turn_session)
                    await start_barrier.wait()
                    res = await svc.chat(
                        owner_session_hash=owner_hash,
                        request=AssistantChatRequest(conversation_id=conv_key, message=text),
                    )
                    await turn_session.commit()
                    return res.conversation_id

            res_a, res_b = await asyncio.gather(
                _concurrent_chat_turn("What documents do I need for MYSY?"),
                _concurrent_chat_turn("Which Gujarat scholarships support B.Tech?"),
            )
            assert res_a == conv_key
            assert res_b == conv_key

            # Verify message_count consistency, exact DB row count, strict monotonic timestamps,
            # and non-interleaved user/assistant role alternation.
            async with factory() as check_session:
                conv_row = (
                    await check_session.execute(
                        select(AssistantConversation).where(
                            AssistantConversation.conversation_key == conv_key
                        )
                    )
                ).scalar_one()
                msgs = list(
                    (
                        await check_session.execute(
                            select(AssistantMessage)
                            .where(AssistantMessage.conversation_id == conv_row.id)
                            .order_by(AssistantMessage.created_at.asc(), AssistantMessage.id.asc())
                        )
                    )
                    .scalars()
                    .all()
                )
                assert conv_row.message_count == 6
                assert len(msgs) == 6
                assert [m.role for m in msgs] == [
                    "user",
                    "assistant",
                    "user",
                    "assistant",
                    "user",
                    "assistant",
                ]
                for prev, curr in itertools.pairwise(msgs):
                    assert curr.created_at > prev.created_at

            # 3. Transaction rollback consistency: uncommitted turn leaves count/messages intact.
            async with factory() as rb_session:
                rb_mgr = ConversationManager(rb_session, ttl_days=7, max_history_turns=8)
                rb_conv = await rb_mgr.get_or_create(
                    owner_session_hash=owner_hash,
                    conversation_key=conv_key,
                    language=Language.EN,
                    for_update=True,
                )
                await rb_mgr.append_turn(
                    conversation=rb_conv,
                    user_message="ROLLED_BACK_SENTINEL_MSG",
                    assistant_message="Should never persist",
                    language=Language.EN,
                    detected_intent="scholarship_discovery",
                    merged_context={"education_level": "pg"},
                    assistant_metadata={},
                )
                await rb_session.rollback()

            async with factory() as after_rb_session:
                conv_after_rb = (
                    await after_rb_session.execute(
                        select(AssistantConversation).where(
                            AssistantConversation.conversation_key == conv_key
                        )
                    )
                ).scalar_one()
                msg_count_after_rb = await after_rb_session.scalar(
                    select(func.count())
                    .select_from(AssistantMessage)
                    .where(AssistantMessage.conversation_id == conv_uuid)
                )
                sentinel_count = await after_rb_session.scalar(
                    select(func.count())
                    .select_from(AssistantMessage)
                    .where(AssistantMessage.content == "ROLLED_BACK_SENTINEL_MSG")
                )
                assert conv_after_rb.message_count == 6
                assert msg_count_after_rb == 6
                assert sentinel_count == 0
                assert "education_level" not in (conv_after_rb.context_attributes or {})

            # 4a. Delete race (stale unlocked reader tries to append after delete commits).
            async with factory() as stale_reader, factory() as deleter:
                r_mgr = ConversationManager(stale_reader, ttl_days=7, max_history_turns=8)
                d_mgr = ConversationManager(deleter, ttl_days=7, max_history_turns=8)

                stale_conv = await r_mgr.get_or_create(
                    owner_session_hash=owner_hash,
                    conversation_key=conv_key,
                    language=Language.EN,
                    for_update=False,
                )
                await d_mgr.delete_owned(owner_session_hash=owner_hash, conversation_key=conv_key)
                await deleter.commit()

                with pytest.raises(AppError) as exc_info:
                    await r_mgr.append_turn(
                        conversation=stale_conv,
                        user_message="After delete message",
                        assistant_message="Should fail cleanly",
                        language=Language.EN,
                        detected_intent="scholarship_discovery",
                        merged_context={},
                        assistant_metadata={},
                    )
                assert exc_info.value.status_code == 404
                assert exc_info.value.code == "CONVERSATION_NOT_FOUND"
                assert exc_info.value.retryable is True

            async with factory() as orphan_check_a:
                assert (
                    await orphan_check_a.scalar(
                        select(func.count())
                        .select_from(AssistantMessage)
                        .where(AssistantMessage.conversation_id == conv_uuid)
                    )
                    == 0
                )

            # 4b. Delete race (simultaneous locked chat turn vs delete on separate connections).
            async with factory() as init2_session:
                init2_mgr = ConversationManager(init2_session, ttl_days=7, max_history_turns=8)
                conv2 = await init2_mgr.get_or_create(
                    owner_session_hash=owner_hash,
                    conversation_key=None,
                    language=Language.EN,
                    for_update=True,
                )
                conv2_key = conv2.conversation_key
                conv2_uuid = conv2.id
                await init2_session.commit()

            race_barrier = asyncio.Barrier(2)

            async def _race_turn() -> None:
                async with factory() as s:
                    mgr = ConversationManager(s, ttl_days=7, max_history_turns=8)
                    await race_barrier.wait()
                    c = await mgr.get_or_create(
                        owner_session_hash=owner_hash,
                        conversation_key=conv2_key,
                        language=Language.EN,
                        for_update=True,
                    )
                    await mgr.append_turn(
                        conversation=c,
                        user_message="Racing turn",
                        assistant_message="Racing reply",
                        language=Language.EN,
                        detected_intent="scholarship_discovery",
                        merged_context={},
                        assistant_metadata={},
                    )
                    await s.commit()

            async def _race_delete() -> None:
                async with factory() as s:
                    mgr = ConversationManager(s, ttl_days=7, max_history_turns=8)
                    await race_barrier.wait()
                    await mgr.delete_owned(
                        owner_session_hash=owner_hash, conversation_key=conv2_key
                    )
                    await s.commit()

            outcomes = await asyncio.gather(_race_turn(), _race_delete(), return_exceptions=True)
            turn_outcome, delete_outcome = outcomes
            # Delete must never fail unexpectedly; if delete wins first, turn gets 404 CONVERSATION_NOT_FOUND.
            assert delete_outcome is None
            if turn_outcome is not None:
                assert isinstance(turn_outcome, AppError)
                assert turn_outcome.status_code == 404
                assert turn_outcome.code == "CONVERSATION_NOT_FOUND"

            async with factory() as final_check:
                assert (
                    await final_check.scalar(
                        select(func.count())
                        .select_from(AssistantConversation)
                        .where(AssistantConversation.id == conv2_uuid)
                    )
                    == 0
                )
                assert (
                    await final_check.scalar(
                        select(func.count())
                        .select_from(AssistantMessage)
                        .where(AssistantMessage.conversation_id == conv2_uuid)
                    )
                    == 0
                )
        finally:
            await engine.dispose()

    asyncio.run(_run())
