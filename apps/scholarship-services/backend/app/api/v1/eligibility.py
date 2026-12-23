"""Deterministic scholarship eligibility evaluation endpoint (Phase C1)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.repositories.eligibility_repository import ScholarshipEligibilityRepository
from app.schemas.eligibility import EligibilityEvaluateRequest, EligibilityEvaluateResponse
from app.services.eligibility_service import EligibilityEvaluationService

router = APIRouter(prefix="/scholarships", tags=["eligibility"])


def get_eligibility_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> EligibilityEvaluationService:
    return EligibilityEvaluationService(ScholarshipEligibilityRepository(session))


@router.post(
    "/{scholarship_id}/eligibility/evaluate",
    response_model=EligibilityEvaluateResponse,
    status_code=status.HTTP_200_OK,
    summary="Evaluate deterministic scholarship eligibility",
    description=(
        "Evaluates a student profile against recorded deterministic scholarship "
        "eligibility rules. Guidance only — never represents official government approval."
    ),
)
async def evaluate_scholarship_eligibility(
    scholarship_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: EligibilityEvaluateRequest,
    service: Annotated[EligibilityEvaluationService, Depends(get_eligibility_service)],
) -> EligibilityEvaluateResponse:
    return await service.evaluate(
        scholarship_id=scholarship_id,
        student_profile=payload.student_profile,
    )
