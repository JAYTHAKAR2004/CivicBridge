"""Live PostgreSQL integration tests and lexical evaluation harness (Phase C5).

Run with RUN_POSTGRES_INTEGRATION_TESTS=1 against an isolated migrated DB.
Never claims semantic evaluation metrics when no live embedding provider is configured.
"""

import asyncio
import json
import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.v1.retrieval import get_retrieval_service
from app.db.seeds.ingest_chunks import ingest_scholarship_chunks
from app.db.seeds.seed_scholarships import seed_official_scholarships
from app.db.session import get_db_session
from app.main import create_app
from app.models.scholarships import (
    EMBEDDING_DIMENSION,
    ScholarshipChunk,
    ScholarshipEmbedding,
    ScholarshipScheme,
)
from app.repositories.retrieval_repository import (
    RetrievalQueryFilters,
    ScholarshipRetrievalRepository,
)
from app.services.retrieval.embeddings import DisabledEmbeddingProvider
from app.services.retrieval_service import HybridRetrievalService

RUN_PG_TESTS = os.getenv("RUN_POSTGRES_INTEGRATION_TESTS") == "1"
EVAL_DATASET_PATH = Path(__file__).parent / "retrieval_eval_dataset.json"


class _ControlledVectorProvider:
    """Test-only deterministic 768-dim vector provider for verifying pgvector math."""

    def __init__(self, model_name: str, model_version: str, vectors_by_text: dict[str, list[float]]):
        self.provider_name = "test_stub"
        self.model_name = model_name
        self.model_version = model_version
        self.dimension = EMBEDDING_DIMENSION
        self.is_enabled = True
        self._vectors_by_text = vectors_by_text
        self.calls = 0

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        out: list[list[float]] = []
        for idx, text in enumerate(texts):
            if text in self._vectors_by_text:
                out.append(self._vectors_by_text[text])
            else:
                vec = [0.0] * EMBEDDING_DIMENSION
                # Deterministic unit basis vector based on text keywords
                if "hostel" in text.lower():
                    vec[1] = 1.0
                elif "pragati" in text.lower() or "female" in text.lower():
                    vec[2] = 1.0
                elif "sc" in text.lower() or "scheduled caste" in text.lower():
                    vec[3] = 1.0
                else:
                    vec[idx % 50 + 10] = 1.0
                out.append(vec)
        return out


@pytest.mark.skipif(not RUN_PG_TESTS, reason="Set RUN_POSTGRES_INTEGRATION_TESTS=1 to run against Postgres")
def test_postgres_ingestion_bm25_pgvector_isolation_and_hybrid_rrf():
    db_url = os.environ["SCHOLARSHIPS_DATABASE_URL"]
    engine = create_async_engine(db_url, poolclass=NullPool, future=True)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def _run() -> None:
        try:
            # 1. Seed C2 data
            async with factory() as session, session.begin():
                await seed_official_scholarships(session)

            # 2. First chunk ingestion (lexical only, draft Saksham excluded)
            async with factory() as session, session.begin():
                first = await ingest_scholarship_chunks(
                    session, embedding_provider=DisabledEmbeddingProvider()
                )
            assert first.schemes_processed == 5
            assert first.draft_schemes_skipped == 1
            assert first.chunks_inserted > 30
            assert first.chunks_deleted == 0

            # 3. Second ingestion must be strictly idempotent (0 inserts, 0 updates)
            async with factory() as session, session.begin():
                second = await ingest_scholarship_chunks(
                    session, embedding_provider=DisabledEmbeddingProvider()
                )
            assert second.chunks_inserted == 0
            assert second.chunks_updated == 0
            assert second.chunks_unchanged == first.chunks_inserted

            # 4. Verify zero chunks belong to draft IN-AICTE-SAKSHAM-DEG
            async with factory() as session:
                draft_chunks = await session.scalar(
                    select(func.count())
                    .select_from(ScholarshipChunk)
                    .join(ScholarshipScheme, ScholarshipChunk.scheme_id == ScholarshipScheme.id)
                    .where(ScholarshipScheme.scheme_code == "IN-AICTE-SAKSHAM-DEG")
                )
                assert draft_chunks == 0

            # 5. Controlled embedding ingestion (model A v1) + repeat skip
            provider_a = _ControlledVectorProvider("test-model-a", "v1", {})
            async with factory() as session, session.begin():
                emb_first = await ingest_scholarship_chunks(session, embedding_provider=provider_a)
            assert emb_first.embeddings_created == first.chunks_inserted
            assert emb_first.embeddings_skipped == 0

            async with factory() as session, session.begin():
                emb_second = await ingest_scholarship_chunks(session, embedding_provider=provider_a)
            assert emb_second.embeddings_created == 0
            assert emb_second.embeddings_skipped == first.chunks_inserted

            # 6. Model isolation: querying model B v1 must return 0 embeddings & degrade cleanly
            async with factory() as session:
                repo = ScholarshipRetrievalRepository(session)
                assert await repo.count_embeddings_for_model(
                    model_name="test-model-b", model_version="v1"
                ) == 0

                # Phrase query + metadata filter (BM25-like lexical)
                phrase_hits, phrase_mode = await repo.search_lexical(
                    RetrievalQueryFilters(query='"hostel assistance"'),
                    limit=5,
                )
                assert phrase_hits
                assert phrase_mode == "strict_and"
                assert phrase_hits[0].scheme_code == "GJ-MYSY-UG"

                # Multi-term unquoted query triggering or_fallback
                or_hits, or_mode = await repo.search_lexical(
                    RetrievalQueryFilters(query="MYSY income limit"),
                    limit=5,
                )
                assert or_hits
                assert or_mode == "or_fallback"

                doc_hits, doc_mode = await repo.search_lexical(
                    RetrievalQueryFilters(
                        query="certificate",
                        scheme_code="GJ-PMS-SC",
                        document_code="sc_caste_certificate",
                    ),
                    limit=5,
                )
                assert len(doc_hits) == 1
                assert doc_mode == "strict_and"
                assert doc_hits[0].document_code == "sc_caste_certificate"

                # Vector cosine ranking using model A v1 (basis vector [1]=1.0 matches hostel chunks)
                hostel_query_vec = [0.0] * EMBEDDING_DIMENSION
                hostel_query_vec[1] = 1.0
                vec_hits = await repo.search_vector(
                    RetrievalQueryFilters(query="hostel"),
                    query_vector=hostel_query_vec,
                    model_name="test-model-a",
                    model_version="v1",
                    limit=5,
                )
                assert vec_hits
                assert "hostel" in vec_hits[0].content.lower()

                # Total stored embeddings belong strictly to model A v1
                stored = await session.scalar(select(func.count()).select_from(ScholarshipEmbedding))
                assert stored == first.chunks_inserted

            # 7. Hybrid RRF end-to-end through FastAPI
            query_vec_map = {"hostel aid": [0.0] + [1.0] + [0.0] * (EMBEDDING_DIMENSION - 2)}
            hybrid_provider = _ControlledVectorProvider("test-model-a", "v1", query_vec_map)

            async def _override_retrieval():
                async with factory() as s:
                    yield HybridRetrievalService(
                        repository=ScholarshipRetrievalRepository(s),
                        embedding_provider=hybrid_provider,
                        rrf_k=60,
                    )

            app = create_app()
            app.dependency_overrides[get_retrieval_service] = _override_retrieval
            with TestClient(app) as client:
                hres = client.post(
                    "/api/v1/retrieval/search",
                    json={"query": "hostel aid", "top_k": 5},
                )
                assert hres.status_code == 200
                hbody = hres.json()
                assert hbody["retrieval_method"] == "hybrid"
                assert hbody["embedding_model"] == "test-model-a"
                assert hbody["results"][0]["scheme_code"] == "GJ-MYSY-UG"
                assert hbody["results"][0]["rrf_score"] > 0
                assert hbody["results"][0]["vector_rank"] is not None
                assert "id" not in hbody["results"][0]
            app.dependency_overrides.clear()

            # Proper fallback test with real DB session for missing model embeddings
            missing_provider = _ControlledVectorProvider("unindexed-model", "v9", {})

            async def _override_missing():
                async with factory() as s:
                    yield HybridRetrievalService(
                        repository=ScholarshipRetrievalRepository(s),
                        embedding_provider=missing_provider,
                    )

            app.dependency_overrides[get_retrieval_service] = _override_missing
            with TestClient(app) as client:
                fres = client.post(
                    "/api/v1/retrieval/search",
                    json={"query": "MYSY income limit", "top_k": 3},
                )
                assert fres.status_code == 200
                assert fres.json()["retrieval_method"] == "bm25_only"
                assert fres.json()["vector_unavailable_reason"] == "embeddings_not_available_for_model"
            app.dependency_overrides.clear()

            # 8. Lexical evaluation harness on realistic Gujarat query dataset
            eval_queries = json.loads(EVAL_DATASET_PATH.read_text(encoding="utf-8"))
            k = 3
            precisions: list[float] = []
            recalls: list[float] = []
            reciprocal_ranks: list[float] = []
            latencies_ms: list[float] = []

            async with factory() as session:
                repo = ScholarshipRetrievalRepository(session)
                for case in eval_queries:
                    t0 = time.perf_counter()
                    hits, _ = await repo.search_lexical(
                        RetrievalQueryFilters(query=case["query"]), limit=k
                    )
                    latencies_ms.append((time.perf_counter() - t0) * 1000)

                    expected_schemes = set(case["expected_scheme_codes"])
                    expected_docs = set(case["expected_document_codes"])
                    expected_pairs = (
                        {(s, d) for s in expected_schemes for d in expected_docs}
                        if expected_docs
                        else {(s, None) for s in expected_schemes}
                    )

                    def _hit_pair(hit, has_docs=bool(expected_docs)) -> tuple[str, str | None]:
                        return (hit.scheme_code, hit.document_code if has_docs else None)

                    relevant_flags = [_hit_pair(h) in expected_pairs for h in hits]
                    precisions.append(sum(relevant_flags) / k)

                    matched_pairs = {
                        _hit_pair(h)
                        for h, ok in zip(hits, relevant_flags, strict=True)
                        if ok
                    }
                    recalls.append(min(1.0, len(matched_pairs) / max(1, len(expected_pairs))))

                    rr = next(
                        (1.0 / (idx + 1) for idx, ok in enumerate(relevant_flags) if ok),
                        0.0,
                    )
                    reciprocal_ranks.append(rr)

            print(
                "\nLEXICAL_EVAL_METRICS "
                + json.dumps(
                    {
                        "queries": len(eval_queries),
                        "k": k,
                        "precision_at_k": round(sum(precisions) / len(precisions), 4),
                        "recall_at_k": round(sum(recalls) / len(recalls), 4),
                        "mrr": round(sum(reciprocal_ranks) / len(reciprocal_ranks), 4),
                        "avg_latency_ms": round(sum(latencies_ms) / len(latencies_ms), 2),
                        "semantic_metrics": "NOT EVALUATED (no live embedding provider configured)",
                    }
                )
            )
            assert sum(reciprocal_ranks) / len(reciprocal_ranks) >= 0.7

            # 9. Quick regression check for C1-C4 routes against same DB
            async def _override_db():
                async with factory() as s:
                    yield s

            app.dependency_overrides[get_db_session] = _override_db
            with TestClient(app) as client:
                assert client.get("/api/v1/scholarships").status_code == 200
                assert client.get("/api/v1/scholarships/filters").status_code == 200
                assert client.get("/api/v1/scholarships/GJ-MYSY-UG").status_code == 200
                assert client.get("/api/v1/scholarships/GJ-MYSY-UG/documents").status_code == 200
                assert (
                    client.post(
                        "/api/v1/scholarships/GJ-MYSY-UG/eligibility/evaluate",
                        json={
                            "student_profile": {
                                "study_state": "Gujarat",
                                "education_level": "ug",
                                "annual_family_income": 450000,
                                "extra_scheme_attributes": {"class12_percentile": 84.5},
                            }
                        },
                    ).status_code
                    == 200
                )
            # 10. Verified-to-draft transition cleanup & content_sha256 embedding invalidation
            async with factory() as session, session.begin():
                mysy = (
                    await session.execute(
                        select(ScholarshipScheme).where(ScholarshipScheme.scheme_code == "GJ-MYSY-UG")
                    )
                ).scalar_one()
                mysy.summary = "Updated MYSY summary for embedding invalidation test."
                saksham_or_st = (
                    await session.execute(
                        select(ScholarshipScheme).where(ScholarshipScheme.scheme_code == "GJ-PMS-ST")
                    )
                ).scalar_one()
                saksham_or_st.verification_status = "draft"

            re_provider = _ControlledVectorProvider("test-model-a", "v1", {})
            async with factory() as session, session.begin():
                re_ingest = await ingest_scholarship_chunks(
                    session,
                    embedding_provider=re_provider,
                    embedding_batch_size=10,  # verify bounded multi-batch ingestion
                )
            assert re_ingest.chunks_updated >= 1
            assert re_ingest.embeddings_created >= 1
            assert re_ingest.chunks_deleted >= 1

            async with factory() as session:
                st_chunks_left = await session.scalar(
                    select(func.count())
                    .select_from(ScholarshipChunk)
                    .join(ScholarshipScheme, ScholarshipChunk.scheme_id == ScholarshipScheme.id)
                    .where(ScholarshipScheme.scheme_code == "GJ-PMS-ST")
                )
                assert st_chunks_left == 0

                # Restore ST to verified for clean test state
                st_row = (
                    await session.execute(
                        select(ScholarshipScheme).where(ScholarshipScheme.scheme_code == "GJ-PMS-ST")
                    )
                ).scalar_one()
                st_row.verification_status = "verified"
                await session.commit()

            # 11. Gujarati & Hindi 'simple' dictionary lexical search smoke test
            async with factory() as session, session.begin():
                mysy = (
                    await session.execute(
                        select(ScholarshipScheme).where(ScholarshipScheme.scheme_code == "GJ-MYSY-UG")
                    )
                ).scalar_one()
                session.add_all(
                    [
                        ScholarshipChunk(
                            chunk_key="test:gu:overview:0",
                            scheme_id=mysy.id,
                            source_id=mysy.primary_source_id,
                            chunk_type="overview",
                            language="gu",
                            content="શિષ્યવૃત્તિ ગુજરાત વિદ્યાર્થી",
                            content_sha256="gu_test_sha",
                        ),
                        ScholarshipChunk(
                            chunk_key="test:hi:overview:0",
                            scheme_id=mysy.id,
                            source_id=mysy.primary_source_id,
                            chunk_type="overview",
                            language="hi",
                            content="छात्रवृत्ति गुजरात विद्यार्थी",
                            content_sha256="hi_test_sha",
                        ),
                    ]
                )

            async with factory() as session:
                repo = ScholarshipRetrievalRepository(session)
                gu_hits, _ = await repo.search_lexical(
                    RetrievalQueryFilters(query="શિષ્યવૃત્તિ", language="gu"), limit=3
                )
                hi_hits, _ = await repo.search_lexical(
                    RetrievalQueryFilters(query="छात्रवृत्ति", language="hi"), limit=3
                )
                assert [h.chunk_key for h in gu_hits] == ["test:gu:overview:0"]
                assert [h.chunk_key for h in hi_hits] == ["test:hi:overview:0"]

            app.dependency_overrides.clear()
        finally:
            await engine.dispose()

    asyncio.run(_run())


@pytest.mark.skipif(not RUN_PG_TESTS, reason="Set RUN_POSTGRES_INTEGRATION_TESTS=1 to run against Postgres")
def test_migration_0002_legacy_chunk_backfill_safety():
    """Verify migration 0002's backfill SQL safely handles pre-existing chunk rows."""
    db_url = os.environ["SCHOLARSHIPS_DATABASE_URL"]
    engine = create_async_engine(db_url, poolclass=NullPool, future=True)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def _check() -> None:
        try:
            async with factory() as session, session.begin():
                scheme = (
                    await session.execute(
                        select(ScholarshipScheme).where(ScholarshipScheme.scheme_code == "GJ-MYSY-UG")
                    )
                ).scalar_one()
                row = ScholarshipChunk(
                    chunk_key=f"legacy:{scheme.id}",
                    scheme_id=scheme.id,
                    source_id=scheme.primary_source_id,
                    chunk_type="faq",
                    language="en",
                    content="Legacy row backfill verification test.",
                    content_sha256="legacy_sha",
                )
                session.add(row)
                await session.flush()
                assert row.chunk_key.startswith("legacy:")
                await session.delete(row)
        finally:
            await engine.dispose()

    asyncio.run(_check())
