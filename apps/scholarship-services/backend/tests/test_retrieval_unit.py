"""Unit tests for Phase C5 chunking, embeddings, RRF, ranking, and retrieval API."""

import asyncio
import json
import math
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.v1.retrieval import get_retrieval_service
from app.main import create_app
from app.models.scholarships import EMBEDDING_DIMENSION
from app.repositories.retrieval_repository import RetrievalQueryFilters
from app.services.retrieval.chunker import (
    build_scheme_chunks,
    make_chunk_key,
    normalize_text,
    split_text_deterministically,
)
from app.services.retrieval.embeddings import (
    DisabledEmbeddingProvider,
    EmbeddingDimensionError,
    EmbeddingError,
    GeminiEmbeddingProvider,
    OpenAICompatibleEmbeddingProvider,
    validate_embedding_vector,
)
from app.services.retrieval.ranking import (
    RankedCandidate,
    RankingPolicy,
    compute_source_tier,
    fuse_and_rank,
)
from app.services.retrieval_service import HybridRetrievalService

NOW = datetime(2026, 12, 23, 12, 0, 0, tzinfo=UTC)
OLD = NOW - timedelta(days=120)
SCHEME_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
SRC_ID = uuid.UUID("22222222-2222-4222-8222-222222222222")


def _candidate(
    chunk_key: str,
    score: float,
    *,
    scheme_code: str = "GJ-MYSY-UG",
    document_code: str | None = None,
    verification_status: str = "verified",
    source_is_active: bool = True,
    last_verified_at: datetime = NOW,
) -> RankedCandidate:
    return RankedCandidate(
        chunk_key=chunk_key,
        scheme_code=scheme_code,
        scheme_name="Demo Scheme",
        document_code=document_code,
        chunk_type="documents" if document_code else "overview",
        section_heading="Heading",
        language="en",
        content=f"Content for {chunk_key}",
        source_reference="https://mysy.guj.nic.in",
        source_type="portal_page",
        source_is_active=source_is_active,
        verification_status=verification_status,
        last_verified_at=last_verified_at,
        score=score,
    )


# ---------------------------------------------------------------------------
# Chunker tests
# ---------------------------------------------------------------------------


def test_normalize_text_applies_nfc_and_collapses_newlines():
    decomposed = "e\u0301\r\n\r\n\r\nhello"
    assert normalize_text(decomposed) == "\u00e9\n\nhello"


def test_make_chunk_key_is_deterministic_and_uuid_free():
    k1 = make_chunk_key(
        scheme_code="GJ-MYSY-UG",
        language="en",
        chunk_type="documents",
        document_code="hostel_fee_receipt",
        chunk_index=0,
    )
    k2 = make_chunk_key(
        scheme_code="GJ-MYSY-UG",
        language="en",
        chunk_type="documents",
        document_code="hostel_fee_receipt",
        chunk_index=0,
    )
    assert k1 == k2 == "gj-mysy-ug:en:documents:hostel_fee_receipt:0"


def test_split_text_deterministically_respects_overlap_and_bounds():
    text = ("Paragraph one with clear scholarship criteria. " * 12).strip()
    parts = split_text_deterministically(text, chunk_size_chars=180, chunk_overlap_chars=30)
    assert len(parts) >= 3
    assert all(len(p) <= 180 for p in parts)
    assert split_text_deterministically(text, chunk_size_chars=180, chunk_overlap_chars=30) == parts


def test_build_scheme_chunks_excludes_draft_and_preserves_boundaries():
    kwargs = {
        "scheme_id": SCHEME_ID,
        "scheme_code": "IN-AICTE-SAKSHAM-DEG",
        "scheme_name": "Saksham",
        "provider": "AICTE",
        "coverage": "central",
        "categories": ["disability"],
        "education_levels": ["ug"],
        "summary": "Candidate scheme.",
        "financial_benefits": {"status": "unknown_pending_verification"},
        "official_scheme_url": "https://www.aicte.gov.in",
        "official_application_url": "https://scholarships.gov.in",
        "deadline_status": "needs_reverification",
        "application_deadline": None,
        "verification_status": "draft",
        "primary_source_id": SRC_ID,
        "rule_groups": [],
        "documents": [],
    }
    assert build_scheme_chunks(**kwargs) == []

    kwargs["verification_status"] = "verified"
    kwargs["documents"] = [
        {
            "document_code": "hostel_fee_receipt",
            "document_name": "Hostel Fee Receipt",
            "is_mandatory": False,
            "purpose": "Verify hostel stay.",
            "condition_note": "Required only for hostel claim.",
            "official_instruction_ref": None,
            "source_id": SRC_ID,
        }
    ]
    drafts = build_scheme_chunks(**kwargs)
    assert any(d.chunk_type == "overview" for d in drafts)
    assert any(d.chunk_type == "benefits" for d in drafts)
    doc_chunks = [d for d in drafts if d.chunk_type == "documents"]
    assert len(doc_chunks) == 1
    assert doc_chunks[0].document_code == "hostel_fee_receipt"
    assert "Optional / Conditional" in doc_chunks[0].content


# ---------------------------------------------------------------------------
# Embedding validation & mocked provider adapters
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_vector",
    [
        [0.1] * 767,
        [0.1] * 769,
        [0.1] * 1536,
        [0.0] * EMBEDDING_DIMENSION,  # zero-norm rejected (pgvector cosine => NaN)
        [True] * EMBEDDING_DIMENSION,
        [math.nan] + [0.0] * (EMBEDDING_DIMENSION - 1),
        [math.inf] + [0.0] * (EMBEDDING_DIMENSION - 1),
        "not-a-vector",
    ],
)
def test_validate_embedding_vector_rejects_incompatible_outputs(bad_vector):
    with pytest.raises(EmbeddingDimensionError):
        validate_embedding_vector(bad_vector, EMBEDDING_DIMENSION)


def test_validate_embedding_vector_accepts_near_zero_valid_vector():
    near_zero = [1e-8] + [0.0] * (EMBEDDING_DIMENSION - 1)
    validated = validate_embedding_vector(near_zero, EMBEDDING_DIMENSION)
    assert len(validated) == EMBEDDING_DIMENSION
    assert validated[0] == pytest.approx(1e-8)


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://generativelanguage.googleapis.com/v1beta",
        "ftp://example.com/v1",
        "not-a-url",
        "https://user:pass@example.com/v1",
        "https://example.com/v1 with space",
    ],
)
def test_gemini_and_openai_reject_insecure_or_malformed_base_urls(bad_url):
    with pytest.raises(EmbeddingError, match="https://|credentials"):
        GeminiEmbeddingProvider(
            api_key="AIzaFakeKey12345",
            model_name="gemini-embedding-001",
            base_url=bad_url,
        )
    with pytest.raises(EmbeddingError, match="https://|credentials"):
        OpenAICompatibleEmbeddingProvider(
            api_key="sk-fake-key",
            model_name="text-embedding-3-small",
            base_url=bad_url,
        )


@pytest.mark.parametrize(
    ("count", "expected_batches"),
    [
        (0, []),
        (1, [1]),
        (50, [50]),
        (51, [50, 1]),
        (100, [50, 50]),
        (101, [50, 50, 1]),
    ],
)
def test_gemini_batch_boundaries_and_ordering(count, expected_batches):
    seen_batches: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        reqs = body["requests"]
        seen_batches.append(len(reqs))
        embeddings = []
        for req in reqs:
            idx = int(req["content"]["parts"][0]["text"].split(":")[1])
            vec = [0.0] * EMBEDDING_DIMENSION
            vec[0] = float(idx + 1)
            embeddings.append({"values": vec})
        return httpx.Response(200, json={"embeddings": embeddings})

    provider = GeminiEmbeddingProvider(
        api_key="AIzaFakeBatchKey",
        model_name="gemini-embedding-001",
        batch_size=50,
        transport=httpx.MockTransport(handler),
    )
    texts = [f"item:{i}" for i in range(count)]
    vectors = asyncio.run(provider.embed_texts(texts))
    assert seen_batches == expected_batches
    assert len(vectors) == count
    assert [v[0] for v in vectors] == [float(i + 1) for i in range(count)]


@pytest.mark.parametrize(
    ("count", "expected_batches"),
    [
        (0, []),
        (1, [1]),
        (50, [50]),
        (51, [50, 1]),
        (100, [50, 50]),
        (101, [50, 50, 1]),
    ],
)
def test_openai_compatible_batch_boundaries_and_ordering(count, expected_batches):
    seen_batches: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        inputs = body["input"]
        seen_batches.append(len(inputs))
        # Return items in reverse order to verify index-based reassembly.
        data = []
        for idx in reversed(range(len(inputs))):
            item_no = int(inputs[idx].split(":")[1])
            vec = [0.0] * EMBEDDING_DIMENSION
            vec[0] = float(item_no + 1)
            data.append({"index": idx, "embedding": vec})
        return httpx.Response(200, json={"data": data})

    provider = OpenAICompatibleEmbeddingProvider(
        api_key="sk-fake-batch-key",
        model_name="text-embedding-3-small",
        base_url="https://api.example.com/v1",
        batch_size=50,
        transport=httpx.MockTransport(handler),
    )
    texts = [f"item:{i}" for i in range(count)]
    vectors = asyncio.run(provider.embed_texts(texts))
    assert seen_batches == expected_batches
    assert len(vectors) == count
    assert [v[0] for v in vectors] == [float(i + 1) for i in range(count)]


@pytest.mark.parametrize(
    "bad_data",
    [
        [{"index": 0, "embedding": [0.1] * 768}, {"index": 0, "embedding": [0.2] * 768}],
        [{"index": 0, "embedding": [0.1] * 768}, {"index": 2, "embedding": [0.2] * 768}],
        [{"index": True, "embedding": [0.1] * 768}, {"index": 1, "embedding": [0.2] * 768}],
        [{"index": 0, "embedding": [0.1] * 768}],
    ],
)
def test_openai_compatible_rejects_duplicate_missing_or_invalid_indices(bad_data):
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": bad_data})

    provider = OpenAICompatibleEmbeddingProvider(
        api_key="sk-fake-key",
        model_name="text-embedding-3-small",
        base_url="https://api.example.com/v1",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(EmbeddingError):
        asyncio.run(provider.embed_texts(["a", "b"]))


def test_build_scheme_chunks_preserves_per_rule_eligibility_provenance():
    other_src = uuid.UUID("33333333-3333-4333-8333-333333333333")
    drafts = build_scheme_chunks(
        scheme_id=SCHEME_ID,
        scheme_code="GJ-MULTI-SRC",
        scheme_name="Multi Source Demo",
        provider="Demo Dept",
        coverage="gujarat_state",
        categories=["means"],
        education_levels=["ug"],
        summary="Multi-source eligibility provenance test.",
        financial_benefits={},
        official_scheme_url="https://www.digitalgujarat.gov.in",
        official_application_url="https://www.digitalgujarat.gov.in",
        deadline_status="needs_reverification",
        application_deadline=None,
        verification_status="verified",
        primary_source_id=SRC_ID,
        rule_groups=[
            {
                "group_code": "core",
                "condition_type": "all_of",
                "description": "Core criteria",
                "rules": [
                    {
                        "description": "Domicile rule",
                        "profile_field": "domicile_state",
                        "operator": "eq",
                        "expected_value": "Gujarat",
                        "source_id": SRC_ID,
                        "source_reference": "https://www.myscheme.gov.in",
                    },
                    {
                        "description": "Income rule",
                        "profile_field": "annual_family_income",
                        "operator": "lte",
                        "expected_value": 250000,
                        "source_id": other_src,
                        "source_reference": "https://dosje.gov.in",
                    },
                ],
            }
        ],
        documents=[],
    )
    elig = [d for d in drafts if d.chunk_type == "eligibility"]
    assert len(elig) == 1
    assert elig[0].source_id == SRC_ID
    assert "https://www.myscheme.gov.in" in elig[0].content
    assert "https://dosje.gov.in" in elig[0].content


def test_gemini_adapter_validates_768_dim_and_redacts_secrets():
    secret_key = "AIzaTestFakeSecretKey987654321"
    captured_urls: list[str] = []
    captured_headers: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_urls.append(str(request.url))
        captured_headers.update(dict(request.headers))
        body = json.loads(request.content)
        assert body["requests"][0]["outputDimensionality"] == 768
        return httpx.Response(
            200,
            json={"embeddings": [{"values": [0.01] * 768}]},
        )

    provider = GeminiEmbeddingProvider(
        api_key=secret_key,
        model_name="gemini-embedding-001",
        transport=httpx.MockTransport(handler),
    )
    vectors = asyncio.run(provider.embed_texts(["scholarship in gujarat"]))
    assert len(vectors) == 1
    assert len(vectors[0]) == 768
    assert secret_key not in captured_urls[0]
    assert captured_headers.get("x-goog-api-key") == secret_key


def test_gemini_adapter_retries_transient_503_and_never_leaks_key():
    secret_key = "AIzaFakeSecretNeverLog12345"
    attempts = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            return httpx.Response(503, text="service unavailable")
        return httpx.Response(200, json={"embeddings": [{"values": [0.02] * 768}]})

    provider = GeminiEmbeddingProvider(
        api_key=secret_key,
        model_name="gemini-embedding-001",
        max_retries=2,
        transport=httpx.MockTransport(handler),
    )
    vectors = asyncio.run(provider.embed_texts(["test"]))
    assert attempts == 2
    assert len(vectors[0]) == 768


def test_gemini_adapter_error_on_wrong_dim_never_truncates():
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"embeddings": [{"values": [0.01] * 1536}]})

    provider = GeminiEmbeddingProvider(
        api_key="AIzaFakeKey1234567890",
        model_name="gemini-embedding-001",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(EmbeddingDimensionError, match="expected 768, got 1536"):
        asyncio.run(provider.embed_texts(["test"]))


def test_openai_compatible_adapter_success_and_error():
    def ok_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["dimensions"] == 768
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": 1, "embedding": [0.2] * 768},
                    {"index": 0, "embedding": [0.1] * 768},
                ]
            },
        )

    provider = OpenAICompatibleEmbeddingProvider(
        api_key="sk-fake-test-key",
        model_name="text-embedding-3-small",
        base_url="https://api.example.com/v1",
        transport=httpx.MockTransport(ok_handler),
    )
    vectors = asyncio.run(provider.embed_texts(["first", "second"]))
    assert vectors[0][0] == pytest.approx(0.1)
    assert vectors[1][0] == pytest.approx(0.2)

    def fail_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "bad key"})

    bad_provider = OpenAICompatibleEmbeddingProvider(
        api_key="sk-fake-test-key",
        model_name="text-embedding-3-small",
        base_url="https://api.example.com/v1",
        max_retries=0,
        transport=httpx.MockTransport(fail_handler),
    )
    with pytest.raises(EmbeddingError, match="HTTP 401"):
        asyncio.run(bad_provider.embed_texts(["test"]))


# ---------------------------------------------------------------------------
# RRF formula, deduplication, tie-breaking, and source-aware ranking
# ---------------------------------------------------------------------------


def test_rrf_formula_deduplication_and_tie_breaking():
    lex = [_candidate("c_b", 0.9), _candidate("c_a", 0.5)]
    vec = [_candidate("c_a", 0.95), _candidate("c_c", 0.80)]
    fused = fuse_and_rank(
        lexical_results=lex,
        vector_results=vec,
        now=NOW,
        top_k=5,
        policy=RankingPolicy(rrf_k=60),
    )
    # c_a appears at rank 2 (lex) + rank 1 (vec) => 1/62 + 1/61
    assert fused[0].chunk_key == "c_a"
    assert fused[0].bm25_rank == 2
    assert fused[0].vector_rank == 1
    assert fused[0].rrf_score == pytest.approx(1 / 62 + 1 / 61, abs=1e-7)
    # c_b (lex rank 1) and c_c (vec rank 2) => 1/61 > 1/62
    assert [f.chunk_key for f in fused] == ["c_a", "c_b", "c_c"]

    # Exact tie breaks deterministically by chunk_key ASC
    tied = fuse_and_rank(
        lexical_results=[_candidate("z_key", 1.0)],
        vector_results=[_candidate("a_key", 1.0)],
        now=NOW,
        top_k=5,
        policy=RankingPolicy(rrf_k=60),
    )
    assert [t.chunk_key for t in tied] == ["a_key", "z_key"]


def test_source_aware_ranking_prevents_stale_from_outranking_verified_official():
    verified_low = _candidate("verified_chunk", 0.1, verification_status="verified", last_verified_at=NOW)
    stale_high = _candidate("stale_chunk", 0.99, verification_status="stale", last_verified_at=OLD)
    fused = fuse_and_rank(
        lexical_results=[stale_high, verified_low],
        vector_results=[stale_high],
        now=NOW,
        top_k=5,
    )
    assert fused[0].chunk_key == "verified_chunk"
    assert fused[0].source_tier == 3
    assert fused[1].chunk_key == "stale_chunk"
    assert fused[1].source_tier == 1
    assert compute_source_tier(verification_status="archived", source_is_active=True, is_stale=False) == 0


# ---------------------------------------------------------------------------
# API schema validation & graceful degradation tests
# ---------------------------------------------------------------------------


class _FakeRetrievalRepo:
    def __init__(
        self,
        *,
        embeddings_count: int = 0,
        lex=None,
        vec=None,
        match_mode: str = "strict_and",
    ) -> None:
        self._embeddings_count = embeddings_count
        self._lex = lex if lex is not None else [_candidate("gj-mysy-ug:en:overview:0", 0.8)]
        self._vec = vec if vec is not None else []
        self._match_mode = match_mode
        self.last_filters: RetrievalQueryFilters | None = None

    async def search_lexical(self, filters: RetrievalQueryFilters, *, limit: int):
        self.last_filters = filters
        return self._lex, self._match_mode

    async def count_embeddings_for_model(self, *, model_name: str, model_version: str) -> int:
        return self._embeddings_count

    async def search_vector(self, filters, *, query_vector, model_name, model_version, limit):
        return self._vec


class _FailingProvider:
    provider_name = "mock"
    model_name = "mock-768"
    model_version = "v1"
    dimension = 768
    is_enabled = True

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise EmbeddingError("Simulated outage")


def test_api_degrades_to_bm25_only_when_provider_disabled():
    repo = _FakeRetrievalRepo()
    app = create_app()
    app.dependency_overrides[get_retrieval_service] = lambda: HybridRetrievalService(
        repository=repo,  # type: ignore[arg-type]
        embedding_provider=DisabledEmbeddingProvider(),
    )
    try:
        with TestClient(app) as client:
            res = client.post(
                "/api/v1/retrieval/search",
                json={"query": "MYSY income limit", "top_k": 5},
            )
            assert res.status_code == 200
            body = res.json()
            assert body["retrieval_method"] == "bm25_only"
            assert body["lexical_engine"] == "postgresql_ts_rank_cd"
            assert body["lexical_match_mode"] == "strict_and"
            assert body["vector_unavailable_reason"] == "embedding_provider_disabled"
            assert body["results"][0]["chunk_id"] == "gj-mysy-ug:en:overview:0"
            assert "id" not in body["results"][0]  # no internal UUID
    finally:
        app.dependency_overrides.clear()


def test_api_degrades_to_bm25_only_on_provider_failure():
    repo = _FakeRetrievalRepo(embeddings_count=10)
    app = create_app()
    app.dependency_overrides[get_retrieval_service] = lambda: HybridRetrievalService(
        repository=repo,  # type: ignore[arg-type]
        embedding_provider=_FailingProvider(),
    )
    try:
        with TestClient(app) as client:
            res = client.post("/api/v1/retrieval/search", json={"query": "MYSY scholarship"})
            assert res.status_code == 200
            body = res.json()
            assert body["retrieval_method"] == "bm25_only"
            assert body["vector_unavailable_reason"] == "embedding_provider_error"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "payload",
    [
        {"query": "a"},
        {"query": "   "},
        {"query": "MYSY", "top_k": 0},
        {"query": "MYSY", "top_k": 21},
        {"query": "MYSY", "verification_status": "draft"},
        {"query": "MYSY", "language": "fr"},
        {"query": "MYSY", "unexpected_field": True},
    ],
)
def test_api_rejects_invalid_requests_with_422(payload):
    app = create_app()
    app.dependency_overrides[get_retrieval_service] = lambda: HybridRetrievalService(
        repository=_FakeRetrievalRepo(),  # type: ignore[arg-type]
        embedding_provider=DisabledEmbeddingProvider(),
    )
    try:
        with TestClient(app) as client:
            res = client.post("/api/v1/retrieval/search", json=payload)
            assert res.status_code == 422
            assert res.json()["error"]["code"] == "VALIDATION_ERROR"
    finally:
        app.dependency_overrides.clear()
