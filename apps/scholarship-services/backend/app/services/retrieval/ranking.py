"""Deterministic Reciprocal Rank Fusion (RRF) and explicit source-aware ranking.

Formula:
    RRF_score(d) = sum(1 / (k + rank_i(d)))

Source-aware ordering guarantees that unverified/stale/archived records can
NEVER outrank verified official content purely due to semantic similarity.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from shared.common.constants import STALENESS_THRESHOLD_DAYS


@dataclass(frozen=True, slots=True)
class RankedCandidate:
    chunk_key: str
    scheme_code: str
    scheme_name: str
    document_code: str | None
    chunk_type: str
    section_heading: str | None
    language: str
    content: str
    source_reference: str
    source_type: str
    source_is_active: bool
    verification_status: str
    last_verified_at: datetime
    score: float


@dataclass(frozen=True, slots=True)
class FusedResult:
    chunk_key: str
    scheme_code: str
    scheme_name: str
    document_code: str | None
    chunk_type: str
    section_heading: str | None
    language: str
    content: str
    source_reference: str
    source_type: str
    source_is_active: bool
    verification_status: str
    last_verified_at: datetime
    is_stale: bool
    bm25_rank: int | None
    bm25_score: float | None
    vector_rank: int | None
    vector_score: float | None
    rrf_score: float
    source_tier: int
    final_rank: int


@dataclass(frozen=True, slots=True)
class RankingPolicy:
    """Explicit configurable ranking policy (zero fabricated credibility scores).

    Ordering precedence:
    1. `source_tier` DESC (`3` verified+active+fresh > `2` verified+active+stale
       > `1` stale+active > `0` archived/inactive). Unverified/stale content can
       never outrank verified official content purely due to semantic similarity.
    2. `rrf_score` DESC (`sum(1 / (rrf_k + rank_i))`).
    3. `chunk_key` ASC (deterministic tie-breaker).
    """

    rrf_k: int = 60
    staleness_days: int = STALENESS_THRESHOLD_DAYS


def compute_source_tier(
    *,
    verification_status: str,
    source_is_active: bool,
    is_stale: bool,
) -> int:
    """Return strict precedence tier (higher = stronger official provenance)."""
    if verification_status == "verified" and source_is_active and not is_stale:
        return 3
    if verification_status == "verified" and source_is_active and is_stale:
        return 2
    if verification_status == "stale" and source_is_active:
        return 1
    return 0


def fuse_and_rank(
    *,
    lexical_results: list[RankedCandidate],
    vector_results: list[RankedCandidate],
    now: datetime,
    top_k: int,
    policy: RankingPolicy | None = None,
) -> list[FusedResult]:
    """Combine lexical (BM25-like) and vector candidates via deterministic RRF."""
    cfg = policy or RankingPolicy()
    if cfg.rrf_k < 1:
        raise ValueError("rrf_k must be >= 1.")
    if top_k < 1:
        return []

    stale_cutoff = now - timedelta(days=cfg.staleness_days)

    entries: dict[str, dict] = {}

    for rank_idx, candidate in enumerate(lexical_results, start=1):
        entry = entries.setdefault(
            candidate.chunk_key,
            {
                "candidate": candidate,
                "bm25_rank": None,
                "bm25_score": None,
                "vector_rank": None,
                "vector_score": None,
            },
        )
        # Keep best (lowest) rank if duplicate chunk_key ever appears in a list.
        if entry["bm25_rank"] is None:
            entry["bm25_rank"] = rank_idx
            entry["bm25_score"] = candidate.score

    for rank_idx, candidate in enumerate(vector_results, start=1):
        entry = entries.setdefault(
            candidate.chunk_key,
            {
                "candidate": candidate,
                "bm25_rank": None,
                "bm25_score": None,
                "vector_rank": None,
                "vector_score": None,
            },
        )
        if entry["vector_rank"] is None:
            entry["vector_rank"] = rank_idx
            entry["vector_score"] = candidate.score

    scored: list[tuple[tuple[int, float, str], dict]] = []
    for chunk_key, entry in entries.items():
        c: RankedCandidate = entry["candidate"]
        is_stale = c.verification_status == "stale" or c.last_verified_at < stale_cutoff
        tier = compute_source_tier(
            verification_status=c.verification_status,
            source_is_active=c.source_is_active,
            is_stale=is_stale,
        )

        rrf_score = 0.0
        if entry["bm25_rank"] is not None:
            rrf_score += 1.0 / (cfg.rrf_k + entry["bm25_rank"])
        if entry["vector_rank"] is not None:
            rrf_score += 1.0 / (cfg.rrf_k + entry["vector_rank"])

        sort_key = (-tier, -rrf_score, chunk_key)
        entry["is_stale"] = is_stale
        entry["source_tier"] = tier
        entry["rrf_score"] = rrf_score
        scored.append((sort_key, entry))

    scored.sort(key=lambda item: item[0])

    results: list[FusedResult] = []
    for final_rank, (_, entry) in enumerate(scored[:top_k], start=1):
        c = entry["candidate"]
        results.append(
            FusedResult(
                chunk_key=c.chunk_key,
                scheme_code=c.scheme_code,
                scheme_name=c.scheme_name,
                document_code=c.document_code,
                chunk_type=c.chunk_type,
                section_heading=c.section_heading,
                language=c.language,
                content=c.content,
                source_reference=c.source_reference,
                source_type=c.source_type,
                source_is_active=c.source_is_active,
                verification_status=c.verification_status,
                last_verified_at=c.last_verified_at,
                is_stale=entry["is_stale"],
                bm25_rank=entry["bm25_rank"],
                bm25_score=entry["bm25_score"],
                vector_rank=entry["vector_rank"],
                vector_score=entry["vector_score"],
                rrf_score=round(entry["rrf_score"], 8),
                source_tier=entry["source_tier"],
                final_rank=final_rank,
            )
        )
    return results
