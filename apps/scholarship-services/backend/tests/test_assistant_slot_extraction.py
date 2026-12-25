"""Regression tests for Phase C6-02: free-text slot extraction & context integrity.

Covers R-01 through R-06 and all original audit reproductions:
- Explicit self-reporting, negation (EN/GU/HI), third-person statements, questions
- Strict income extraction (benefits/fees/limits/ranges/monthly excluded)
- Strict academic percentage extraction (non-academic/ranges/questions excluded)
- UG/PG recognition with word boundaries and punctuation
- B.E./BE vs B.Ed. vs BSc vs B.Tech vs M.E. vs M.Tech classification
- Explicit `request.context` precedence & preserving prior confirmed context
- Zero accidental C1 eligibility changes from unrelated questions
"""

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from shared.common.enums import EligibilityStatus

from app.schemas.assistant import AssistantChatRequest
from app.schemas.eligibility import EligibilityEvaluateResponse, StudentEligibilityProfile
from app.schemas.retrieval import RetrievalSearchResponse
from app.services.assistant.conversation_manager import merge_inferred_context_attributes
from app.services.assistant.handlers import AssistantToolHandlers
from app.services.assistant.intent import extract_non_pii_attributes
from app.services.assistant.llm_provider import DisabledLLMProvider
from app.services.assistant_service import ScholarshipAssistantService

# ---------------------------------------------------------------------------
# Original independent audit reproductions
# ---------------------------------------------------------------------------


def test_original_audit_reproductions_fixed() -> None:
    assert extract_non_pii_attributes("I have no disability and no gap year") == {
        "has_disability": False
    }
    assert extract_non_pii_attributes("I have no disability and I did not take a gap year") == {
        "has_disability": False,
        "extra_scheme_attributes": {"gap_year_after_class12": False},
    }
    assert extract_non_pii_attributes("Does MYSY cover 2 lakh tuition fee?") == {}
    assert extract_non_pii_attributes("I am 100% sure about applying") == {}
    assert extract_non_pii_attributes("I am in PG.") == {"education_level": "pg"}


# ---------------------------------------------------------------------------
# R-01: Explicit self-report, negation (EN/HI/GU), third-person, questions
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("message", "expected_disability"),
    [
        ("I have a disability", True),
        ("I am a person with a disability", True),
        ("I do not have a disability", False),
        ("I don't have a disability", False),
        ("I am not disabled", False),
        ("My father has a disability", None),
        ("My sister is disabled", None),
        ("Does this scholarship support disabled students?", None),
        ("I have a disability but I do not have a disability", None),
        ("मैं दिव्यांग हूँ", True),
        ("मैं दिव्यांग नहीं हूँ", False),
        ("હું દિવ્યાંગ છું", True),
        ("હું દિવ્યાંગ નથી", False),
        ("क्या यह छात्रवृत्ति दिव्यांग छात्रों के लिए है?", None),
        ("શું આ શિષ્યવૃત્તિ દિવ્યાંગ વિદ્યાર્થીઓ માટે છે?", None),
    ],
)
def test_r01_disability_self_report_negation_and_third_person(
    message: str, expected_disability: bool | None
) -> None:
    attrs = extract_non_pii_attributes(message)
    assert attrs.get("has_disability") is expected_disability


@pytest.mark.parametrize(
    ("message", "expected_gap"),
    [
        ("I had a gap year after Class 12", True),
        ("I took a drop year", True),
        ("I did not take a gap year", False),
        ("I didn't have a gap year after Class 12", False),
        ("I have no gap year", False),
        ("Can students with a gap year apply?", None),
        ("My brother took a gap year after Class 12", None),
        ("मेरा गैप ईयर है", True),
        ("मेरा गैप ईयर नहीं है", False),
        ("મારે ગેપ યર છે", True),
        ("મારે ગેપ યર નથી", False),
    ],
)
def test_r01_gap_year_self_report_negation_and_third_person(
    message: str, expected_gap: bool | None
) -> None:
    attrs = extract_non_pii_attributes(message)
    actual = attrs.get("extra_scheme_attributes", {}).get("gap_year_after_class12")
    assert actual is expected_gap


# ---------------------------------------------------------------------------
# R-02: Strict income extraction
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("message", "expected_income"),
    [
        ("Does MYSY cover 2 lakh tuition fee?", None),
        ("The scholarship provides 3 lakh assistance.", None),
        ("Is the income limit 2 lakh?", None),
        ("My monthly salary is 30000.", None),
        ("Our family income is between 2 lakh and 3 lakh.", None),
        ("My family income is 2 to 3 lakh.", None),
        ("My father said the scheme ceiling is 6 lakh.", None),
        ("My annual family income is 4 lakh.", 400000),
        ("My family income is around 2 lakh.", 200000),
        ("Our family income is ₹2,50,000.", 250000),
        ("My annual income is 350000.", 350000),
    ],
)
def test_r02_strict_income_extraction(message: str, expected_income: int | None) -> None:
    attrs = extract_non_pii_attributes(message)
    assert attrs.get("annual_family_income") == expected_income


# ---------------------------------------------------------------------------
# R-03: Strict academic percentage extraction
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("message", "expected_pct"),
    [
        ("I scored 85% in Class 12.", 85.0),
        ("My graduation percentage is 78%.", 78.0),
        ("I got 82.5 percent in HSC.", 82.5),
        ("I am 100% sure about applying.", None),
        ("The scholarship provides 100% tuition coverage.", None),
        ("Is 75% required?", None),
        ("My marks are between 70% and 80%.", None),
        ("My friend scored 92% in Class 12.", None),
    ],
)
def test_r03_strict_academic_percentage_extraction(
    message: str, expected_pct: float | None
) -> None:
    attrs = extract_non_pii_attributes(message)
    assert attrs.get("academic_percentage") == expected_pct


# ---------------------------------------------------------------------------
# R-04: UG/PG word boundaries and punctuation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("message", "expected_level"),
    [
        ("PG", "pg"),
        ("PG.", "pg"),
        ("PG?", "pg"),
        ("I am in PG", "pg"),
        ("UG", "ug"),
        ("UG.", "ug"),
        ("UG?", "ug"),
        ("I am studying UG", "ug"),
        ("Does this scheme cover PG?", None),
        ("Is UG required?", None),
        ("Scholarships for UG students?", None),
        ("Suggest a debug tool for plugging bugs", None),
        ("I want an upgrade guide", None),
    ],
)
def test_r04_ug_pg_boundaries_and_punctuation(message: str, expected_level: str | None) -> None:
    attrs = extract_non_pii_attributes(message)
    assert attrs.get("education_level") == expected_level


# ---------------------------------------------------------------------------
# R-05: Degree classification (B.E. vs B.Ed., no "be"/"me" collisions)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("message", "expected_level", "expected_course", "expected_tech"),
    [
        ("B.E.", "ug", "B.Tech/B.E.", True),
        ("I am studying B.E.", "ug", "B.Tech/B.E.", True),
        ("BE", "ug", "B.Tech/B.E.", True),
        ("I am doing BE", "ug", "B.Tech/B.E.", True),
        ("B.Ed.", "ug", "B.Ed.", False),
        ("I am pursuing B.Ed.", "ug", "B.Ed.", False),
        ("I am studying BSc", "ug", "B.Sc.", False),
        ("I am pursuing B.Tech", "ug", "B.Tech/B.E.", True),
        ("I am pursuing M.E.", "pg", "M.E.", True),
        ("I am pursuing M.Tech", "pg", "M.Tech", True),
        ("I am doing M.Tech in engineering", "pg", "M.Tech", True),
        ("I want to be eligible for scholarships", None, None, False),
        ("Tell me about scholarships", None, None, False),
    ],
)
def test_r05_degree_classification_no_collisions(
    message: str,
    expected_level: str | None,
    expected_course: str | None,
    expected_tech: bool,
) -> None:
    attrs = extract_non_pii_attributes(message)
    assert attrs.get("education_level") == expected_level
    assert attrs.get("course_name") == expected_course
    actual_tech = bool(attrs.get("extra_scheme_attributes", {}).get("course_is_technical_degree"))
    assert actual_tech is expected_tech


# ---------------------------------------------------------------------------
# R-06: Explicit request.context precedence & preserving confirmed context
# ---------------------------------------------------------------------------


def test_r06_merge_inferred_does_not_overwrite_existing_confirmed_values() -> None:
    existing = {
        "annual_family_income": 500000,
        "education_level": "ug",
        "extra_scheme_attributes": {"gap_year_after_class12": False},
    }
    inferred = {
        "annual_family_income": 200000,  # must NOT overwrite
        "education_level": "pg",  # must NOT overwrite
        "domicile_state": "Gujarat",  # fills missing field
        "extra_scheme_attributes": {
            "gap_year_after_class12": True,  # must NOT overwrite
            "class12_percentile": 90.0,  # fills missing field
        },
    }
    merged = merge_inferred_context_attributes(existing, inferred)
    assert merged["annual_family_income"] == 500000
    assert merged["education_level"] == "ug"
    assert merged["domicile_state"] == "Gujarat"
    assert merged["extra_scheme_attributes"] == {
        "gap_year_after_class12": False,
        "class12_percentile": 90.0,
    }


def test_r06_explicit_context_overrides_inference_and_protects_c1_input() -> None:
    class _FakeConvMgr:
        def __init__(self) -> None:
            self.conv = SimpleNamespace(
                id="internal-id",
                conversation_key="conv_c602_prec",
                language="en",
                context_attributes={"annual_family_income": 900000},
                last_intent=None,
                message_count=2,
                created_at=datetime(2026, 12, 1, tzinfo=UTC),
                updated_at=datetime(2026, 12, 1, tzinfo=UTC),
                expires_at=datetime(2026, 12, 8, tzinfo=UTC),
            )
            self.saved_turns: list[dict] = []

        async def get_or_create(self, **kwargs):
            return self.conv

        async def get_recent_messages(self, conversation):
            return [SimpleNamespace(role="user", content="Prior turn")]

        async def append_turn(self, **kwargs):
            self.saved_turns.append(kwargs)
            self.conv.context_attributes = kwargs["merged_context"]

    class _FakeRetrieval:
        async def search(self, req) -> RetrievalSearchResponse:
            return RetrievalSearchResponse(
                query=req.query,
                language=req.language,
                retrieval_method="bm25_only",
                lexical_match_mode="strict_and",
                rrf_k=60,
                total_results=0,
                results=[],
            )

    class _FakeDiscovery:
        async def list_scholarships(self, filters):
            return SimpleNamespace(items=[])

        async def get_scholarship_detail(self, scheme_code: str):
            return SimpleNamespace(scheme_code=scheme_code, verification_status="verified")

    class _SpyElig:
        def __init__(self) -> None:
            self.seen_incomes: list[float | None] = []

        async def evaluate(self, *, scholarship_id: str, student_profile):
            self.seen_incomes.append(student_profile.annual_family_income)
            return EligibilityEvaluateResponse(
                scholarship_id=scholarship_id,
                eligibility_status=EligibilityStatus.NOT_ELIGIBLE,
                status_label="Not eligible",
                evaluated_at=datetime(2026, 12, 1, tzinfo=UTC),
                satisfied_criteria=[],
                unmet_criteria=[],
                missing_information=[],
                warnings=[],
                explanation="Deterministic rule result.",
                profile_fields_used=["annual_family_income"],
                disclaimer="Guidance only.",
            )

    class _FakeDocs:
        async def get_documents(self, **kwargs):
            return None

    # Turn A: Benefit/question message MUST NOT overwrite confirmed prior income (900000)
    conv_mgr = _FakeConvMgr()
    elig_spy = _SpyElig()
    service = ScholarshipAssistantService(
        conversation_manager=conv_mgr,
        handlers=AssistantToolHandlers(
            discovery_service=_FakeDiscovery(),
            retrieval_service=_FakeRetrieval(),
            eligibility_service=elig_spy,
            document_service=_FakeDocs(),
        ),
        llm_provider=DisabledLLMProvider(),
    )
    asyncio.run(
        service.chat(
            owner_session_hash="owner_1",
            request=AssistantChatRequest(
                conversation_id="conv_c602_prec",
                message="Does MYSY cover 2 lakh tuition fee? I am 100% sure I want to check.",
            ),
        )
    )
    assert conv_mgr.conv.context_attributes["annual_family_income"] == 900000
    assert "academic_percentage" not in conv_mgr.conv.context_attributes
    assert all(inc == 900000 for inc in elig_spy.seen_incomes)

    # Turn B: Free-text says 2 lakh, explicit request.context says 800000 -> 800000 wins!
    elig_spy.seen_incomes.clear()
    asyncio.run(
        service.chat(
            owner_session_hash="owner_1",
            request=AssistantChatRequest(
                conversation_id="conv_c602_prec",
                message="My family income is 2 lakh. Am I eligible for MYSY?",
                context=StudentEligibilityProfile(annual_family_income=800000),
            ),
        )
    )
    assert conv_mgr.conv.context_attributes["annual_family_income"] == 800000
    assert elig_spy.seen_incomes
    assert all(inc == 800000 for inc in elig_spy.seen_incomes)


# ---------------------------------------------------------------------------
# ADV-01 through ADV-06 + ADV-08 service-level regression tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "uncertain_msg",
    [
        "I am not sure whether I have a gap year.",
        "I am unsure about my disability status.",
        "Maybe I have a gap year.",
        "I don't know whether I qualify.",
        "शायद मेरा गैप ईयर है",
        "હું દિવ્યાંગ છું કે નહીં તે ખબર નથી",
    ],
)
def test_adv01_uncertainty_never_produces_boolean_attributes(uncertain_msg: str) -> None:
    attrs = extract_non_pii_attributes(uncertain_msg)
    assert "has_disability" not in attrs
    assert "gap_year_after_class12" not in attrs.get("extra_scheme_attributes", {})


@pytest.mark.parametrize(
    "negated_edu_msg",
    [
        "I am not studying B.E.",
        "I am not pursuing M.Tech.",
        "I am not in PG.",
        "I am not doing B.Tech.",
    ],
)
def test_adv02_negated_education_never_extracted(negated_edu_msg: str) -> None:
    attrs = extract_non_pii_attributes(negated_edu_msg)
    assert "education_level" not in attrs
    assert "course_name" not in attrs
    assert "course_is_technical_degree" not in attrs.get("extra_scheme_attributes", {})


@pytest.mark.parametrize(
    ("msg", "expected_level", "expected_course"),
    [
        ("I completed B.E. and am now pursuing M.Tech.", "pg", "M.Tech"),
        ("I completed B.E. Now I am pursuing M.Tech.", "pg", "M.Tech"),
        ("I graduated in B.Sc. and currently study M.Tech.", "pg", "M.Tech"),
        ("I completed B.E. and may pursue M.Tech.", None, None),
    ],
)
def test_adv03_current_vs_completed_degree(
    msg: str, expected_level: str | None, expected_course: str | None
) -> None:
    attrs = extract_non_pii_attributes(msg)
    assert attrs.get("education_level") == expected_level
    assert attrs.get("course_name") == expected_course


@pytest.mark.parametrize(
    "conflicting_indic",
    [
        "मैं दिव्यांग हूँ। मैं दिव्यांग नहीं हूँ।",
        "હું દિવ્યાંગ છું. હું દિવ્યાંગ નથી.",
    ],
)
def test_adv04_indic_sentence_boundaries_catch_conflicts(conflicting_indic: str) -> None:
    attrs = extract_non_pii_attributes(conflicting_indic)
    assert "has_disability" not in attrs


@pytest.mark.parametrize(
    "hypothetical_or_correction",
    [
        "Suppose my family income is 2 lakh.",
        "If my family income is 2 lakh, am I eligible?",
        "If my marks are 82.5%, am I eligible?",
        "Assume my income is 3 lakh.",
        "My annual family income is 2 lakh, but actually it is 3 lakh.",
        "My income is 2 lakh. Correction: it is 3 lakh.",
        "I mean my income is 3 lakh.",
        "My income is 2 lakh; however I actually mean 3 lakh",
    ],
)
def test_adv05_hypothetical_and_correction_omitted(hypothetical_or_correction: str) -> None:
    attrs = extract_non_pii_attributes(hypothetical_or_correction)
    assert "annual_family_income" not in attrs
    assert "academic_percentage" not in attrs


def test_adv06_multiple_percentages_omitted_single_preserved() -> None:
    assert "academic_percentage" not in extract_non_pii_attributes("I got 82.5% and also 90%.")
    assert extract_non_pii_attributes("I scored 82.5% in Class 12.")["academic_percentage"] == 82.5


def test_adv08_service_level_persisted_context_and_c1_inputs() -> None:
    class _StateConvMgr:
        def __init__(self, initial_context: dict) -> None:
            self.conv = SimpleNamespace(
                id="internal-id",
                conversation_key="conv_adv08",
                language="en",
                context_attributes=dict(initial_context),
                last_intent=None,
                message_count=2,
                created_at=datetime(2026, 12, 1, tzinfo=UTC),
                updated_at=datetime(2026, 12, 1, tzinfo=UTC),
                expires_at=datetime(2026, 12, 8, tzinfo=UTC),
            )

        async def get_or_create(self, **kwargs):
            return self.conv

        async def get_recent_messages(self, conversation):
            return [SimpleNamespace(role="user", content="Prior turn")]

        async def append_turn(self, **kwargs):
            self.conv.context_attributes = kwargs["merged_context"]
            self.conv.message_count += 2

    class _FakeRetrieval:
        def __init__(self) -> None:
            self.calls = 0

        async def search(self, req) -> RetrievalSearchResponse:
            self.calls += 1
            return RetrievalSearchResponse(
                query=req.query,
                language=req.language,
                retrieval_method="bm25_only",
                lexical_match_mode="strict_and",
                rrf_k=60,
                total_results=0,
                results=[],
            )

    class _FakeDiscovery:
        async def list_scholarships(self, filters):
            return SimpleNamespace(items=[])

        async def get_scholarship_detail(self, scheme_code: str):
            return SimpleNamespace(scheme_code=scheme_code, verification_status="verified")

    class _SpyElig:
        def __init__(self) -> None:
            self.profiles: list[dict] = []

        async def evaluate(self, *, scholarship_id: str, student_profile):
            self.profiles.append(student_profile.model_dump(exclude_none=True))
            return EligibilityEvaluateResponse(
                scholarship_id=scholarship_id,
                eligibility_status=EligibilityStatus.INSUFFICIENT_INFORMATION,
                status_label="Insufficient information",
                evaluated_at=datetime(2026, 12, 1, tzinfo=UTC),
                satisfied_criteria=[],
                unmet_criteria=[],
                missing_information=[],
                warnings=[],
                explanation="Deterministic rule result.",
                profile_fields_used=[],
                disclaimer="Guidance only.",
            )

    class _FakeDocs:
        async def get_documents(self, **kwargs):
            return None

    def _make_service(initial_context: dict):
        cm = _StateConvMgr(initial_context)
        ret = _FakeRetrieval()
        elig = _SpyElig()
        svc = ScholarshipAssistantService(
            conversation_manager=cm,
            handlers=AssistantToolHandlers(
                discovery_service=_FakeDiscovery(),
                retrieval_service=ret,
                eligibility_service=elig,
                document_service=_FakeDocs(),
            ),
            llm_provider=DisabledLLMProvider(),
        )
        return svc, cm, ret, elig

    # 1 & 2. Negated disability/gap + uncertain statements never become positive facts
    svc, cm, _ret, elig = _make_service({})
    asyncio.run(
        svc.chat(
            owner_session_hash="o1",
            request=AssistantChatRequest(
                conversation_id="conv_adv08",
                message=(
                    "I do not have a disability. I am not sure whether I have a gap year. "
                    "Am I eligible for MYSY?"
                ),
            ),
        )
    )
    assert cm.conv.context_attributes.get("has_disability") is False
    assert "gap_year_after_class12" not in cm.conv.context_attributes.get(
        "extra_scheme_attributes", {}
    )
    assert elig.profiles
    assert elig.profiles[0].get("has_disability") is False

    # 3. Completed B.E. does not overwrite current M.Tech in persisted context or C1 input
    svc2, cm2, _ret2, elig2 = _make_service({})
    asyncio.run(
        svc2.chat(
            owner_session_hash="o1",
            request=AssistantChatRequest(
                conversation_id="conv_adv08",
                message="I completed B.E. and am now pursuing M.Tech. Am I eligible for MYSY?",
            ),
        )
    )
    assert cm2.conv.context_attributes.get("education_level") == "pg"
    assert cm2.conv.context_attributes.get("course_name") == "M.Tech"
    assert elig2.profiles[0].get("education_level") == "pg"

    # 4 & 5. Hypothetical income/marks and multiple percentages do not enter context or C1
    svc3, cm3, _ret3, elig3 = _make_service({"annual_family_income": 600000})
    asyncio.run(
        svc3.chat(
            owner_session_hash="o1",
            request=AssistantChatRequest(
                conversation_id="conv_adv08",
                message=(
                    "If my family income is 2 lakh, am I eligible for MYSY? "
                    "I got 82.5% and also 90%."
                ),
            ),
        )
    )
    assert cm3.conv.context_attributes["annual_family_income"] == 600000
    assert "academic_percentage" not in cm3.conv.context_attributes
    assert elig3.profiles[0]["annual_family_income"] == 600000
    assert "academic_percentage" not in elig3.profiles[0]

    # 6a. Safe-redacted sensitive message skips inferred attribute merging (no 2 lakh stored/sent)
    svc4, cm4, _ret4, elig4 = _make_service({"education_level": "ug"})
    asyncio.run(
        svc4.chat(
            owner_session_hash="o1",
            request=AssistantChatRequest(
                conversation_id="conv_adv08",
                message="My Aadhaar is 1234 5678 9012, my family income is 2 lakh, MYSY?",
            ),
        )
    )
    assert cm4.conv.context_attributes == {"education_level": "ug"}
    assert all("annual_family_income" not in p for p in elig4.profiles)

    # 6b. Fail-closed credential message skips inferred merging AND external processing entirely
    svc4b, cm4b, ret4b, elig4b = _make_service({"education_level": "ug"})
    resp4b = asyncio.run(
        svc4b.chat(
            owner_session_hash="o1",
            request=AssistantChatRequest(
                conversation_id="conv_adv08",
                message="My password is SecretPassword123, my family income is 2 lakh, MYSY?",
            ),
        )
    )
    assert resp4b.llm_status == "skipped_privacy"
    assert ret4b.calls == 0
    assert elig4b.profiles == []
    assert cm4b.conv.context_attributes == {"education_level": "ug"}

    # 7 & 8. Explicit validated request.context overrides & ambiguous free text preserves context
    svc5, cm5, _ret5, elig5 = _make_service({"annual_family_income": 700000})
    asyncio.run(
        svc5.chat(
            owner_session_hash="o1",
            request=AssistantChatRequest(
                conversation_id="conv_adv08",
                message="My income is 2 lakh. Correction: it is 3 lakh. Am I eligible for MYSY?",
            ),
        )
    )
    assert cm5.conv.context_attributes["annual_family_income"] == 700000
    assert elig5.profiles[0]["annual_family_income"] == 700000

    elig5.profiles.clear()
    asyncio.run(
        svc5.chat(
            owner_session_hash="o1",
            request=AssistantChatRequest(
                conversation_id="conv_adv08",
                message="My income is 1 lakh. Am I eligible for MYSY?",
                context=StudentEligibilityProfile(annual_family_income=550000),
            ),
        )
    )
    assert cm5.conv.context_attributes["annual_family_income"] == 550000
    assert elig5.profiles[0]["annual_family_income"] == 550000
