"""Allowlisted tool handlers wrapping existing C1, C3, C4, and C5 services directly.

Zero duplication of retrieval, discovery, document guidance, or deterministic
eligibility logic. The LLM can never call unallowlisted tools or override
deterministic C1 eligibility outcomes.
"""

import logging
from typing import Any

from pydantic import ValidationError
from shared.common.enums import EducationLevel, Language

from app.core.exceptions import AppError
from app.repositories.scholarship_repository import ScholarshipListFilters
from app.schemas.documents import ScholarshipDocumentsResponse
from app.schemas.eligibility import EligibilityEvaluateResponse, StudentEligibilityProfile
from app.schemas.retrieval import (
    RetrievalFiltersSchema,
    RetrievalSearchRequest,
    RetrievalSearchResponse,
)
from app.schemas.scholarships import ScholarshipDetailResponse, ScholarshipSummaryResponse
from app.services.assistant.privacy import sanitize_user_text
from app.services.discovery_service import ScholarshipDiscoveryService
from app.services.document_service import DocumentGuidanceService
from app.services.eligibility_service import EligibilityEvaluationService
from app.services.retrieval_service import HybridRetrievalService

logger = logging.getLogger(__name__)


class AssistantToolHandlers:
    """Read-only allowlisted handlers connecting Phase C6 to C1, C3, C4, and C5."""

    def __init__(
        self,
        *,
        discovery_service: ScholarshipDiscoveryService,
        retrieval_service: HybridRetrievalService,
        eligibility_service: EligibilityEvaluationService,
        document_service: DocumentGuidanceService,
        rrf_k: int = 60,
    ) -> None:
        self._discovery = discovery_service
        self._retrieval = retrieval_service
        self._eligibility = eligibility_service
        self._documents = document_service
        self._rrf_k = rrf_k

    async def search_evidence(
        self,
        *,
        query: str,
        language: Language,
        scheme_code: str | None = None,
        education_level: str | None = None,
        top_k: int = 6,
    ) -> RetrievalSearchResponse:
        # Defense-in-depth privacy boundary: never forward raw sensitive text to C5
        # lexical search or external embedding providers even if called directly.
        privacy = sanitize_user_text(query)
        if not privacy.allow_external_processing:
            return RetrievalSearchResponse(
                query="",
                language=language,
                retrieval_method="bm25_only",
                lexical_match_mode="strict_and",
                vector_unavailable_reason="privacy_short_circuit",
                rrf_k=self._rrf_k,
                total_results=0,
                results=[],
            )
        safe_query = privacy.safe_message[:1000]
        # Phase C5 chunks are currently English-indexed; retrieve English chunks when
        # GU/HI chunks are absent so factual grounding remains intact with honest fallback.
        filters = None
        if education_level in (EducationLevel.UG.value, EducationLevel.PG.value):
            filters = RetrievalFiltersSchema(education_level=EducationLevel(education_level))
        req = RetrievalSearchRequest(
            query=safe_query,
            language=language,
            top_k=max(1, min(top_k, 10)),
            scheme_code=scheme_code,
            filters=filters,
        )
        res = await self._retrieval.search(req)
        if not res.results and language is not Language.EN:
            fallback_req = RetrievalSearchRequest(
                query=safe_query,
                language=Language.EN,
                top_k=max(1, min(top_k, 10)),
                scheme_code=scheme_code,
                filters=filters,
            )
            return await self._retrieval.search(fallback_req)
        return res

    async def list_matching_schemes(
        self,
        *,
        education_level: str | None = None,
        income_ceiling: float | None = None,
        page_size: int = 5,
    ) -> list[ScholarshipSummaryResponse]:
        filters = ScholarshipListFilters(
            education_level=education_level,
            income_ceiling=None if income_ceiling is None else _to_decimal(income_ceiling),
            page=1,
            page_size=min(page_size, 10),
        )
        listing = await self._discovery.list_scholarships(filters)
        return listing.items

    async def get_scheme_detail(self, scheme_code: str) -> ScholarshipDetailResponse | None:
        try:
            return await self._discovery.get_scholarship_detail(scheme_code)
        except AppError as exc:
            if exc.status_code == 404:
                return None
            raise

    async def evaluate_eligibility(
        self,
        *,
        scheme_code: str,
        attributes: dict[str, Any],
    ) -> EligibilityEvaluateResponse | None:
        # C6-08: Exclude draft/unverified schemes before calling C1.
        # C3 get_scholarship_detail() excludes draft schemes (returns 404 -> None).
        detail = await self.get_scheme_detail(scheme_code)
        if detail is None or detail.verification_status == "draft":
            return None

        # C6-09: Partial field-level validation so one invalid field does NOT wipe the
        # entire StudentEligibilityProfile. Invalid values are dropped and never guessed.
        allowed_keys = set(StudentEligibilityProfile.model_fields.keys())
        sanitized = {k: v for k, v in attributes.items() if k in allowed_keys and v is not None}
        profile = _build_partial_profile(sanitized)
        try:
            return await self._eligibility.evaluate(
                scholarship_id=scheme_code,
                student_profile=profile,
            )
        except AppError as exc:
            if exc.status_code == 404:
                return None
            raise

    async def get_documents(
        self,
        *,
        scheme_code: str,
        language: Language,
    ) -> ScholarshipDocumentsResponse | None:
        try:
            return await self._documents.get_documents(
                scholarship_id=scheme_code,
                language=language,
            )
        except AppError as exc:
            if exc.status_code == 404:
                return None
            raise


def _build_partial_profile(sanitized: dict[str, Any]) -> StudentEligibilityProfile:
    """Validate profile fields independently so valid attributes survive bad peers (C6-09)."""
    try:
        return StudentEligibilityProfile.model_validate(sanitized)
    except ValidationError:
        pass

    valid_fields: dict[str, Any] = {}
    dropped_fields: list[str] = []
    for key, value in sanitized.items():
        if key == "extra_scheme_attributes" and isinstance(value, dict):
            valid_extra: dict[str, Any] = {}
            for ek, ev in value.items():
                try:
                    StudentEligibilityProfile.model_validate({"extra_scheme_attributes": {ek: ev}})
                    valid_extra[ek] = ev
                except ValidationError:
                    dropped_fields.append(f"extra_scheme_attributes.{ek}")
            if valid_extra:
                valid_fields["extra_scheme_attributes"] = valid_extra
            continue
        try:
            StudentEligibilityProfile.model_validate({key: value})
            valid_fields[key] = value
        except ValidationError:
            dropped_fields.append(key)

    if dropped_fields:
        # Log field names ONLY — never raw attribute values.
        logger.warning(
            "Dropped invalid eligibility profile fields during partial validation",
            extra={"extra_data": {"dropped_fields": dropped_fields}},
        )
    return StudentEligibilityProfile.model_validate(valid_fields)


def _to_decimal(value: float):
    from decimal import Decimal

    return Decimal(str(value))
