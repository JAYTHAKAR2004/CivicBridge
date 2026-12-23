"""Public read-only Scholarship Discovery endpoints (Phase C3)."""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.repositories.scholarship_repository import (
    DiscoverableStatus,
    ScholarshipDiscoveryRepository,
    ScholarshipListFilters,
    ScholarshipSortOption,
)
from app.schemas.documents import ScholarshipDocumentsResponse
from app.schemas.scholarships import (
    ScholarshipDetailResponse,
    ScholarshipFiltersResponse,
    ScholarshipListResponse,
)
from app.services.discovery_service import ScholarshipDiscoveryService
from app.services.document_service import DocumentGuidanceService
from shared.common.constants import MAX_PAGE_SIZE
from shared.common.enums import Coverage, EducationLevel, Language, ScholarshipCategory

router = APIRouter(prefix="/scholarships", tags=["scholarships"])


def get_discovery_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ScholarshipDiscoveryService:
    return ScholarshipDiscoveryService(ScholarshipDiscoveryRepository(session))


def get_document_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DocumentGuidanceService:
    return DocumentGuidanceService(ScholarshipDiscoveryRepository(session))


# NOTE: `/filters` MUST be declared before `/{scholarship_id}` so FastAPI matches
# the static path rather than capturing "filters" as a scholarship identifier.
@router.get(
    "/filters",
    response_model=ScholarshipFiltersResponse,
    status_code=status.HTTP_200_OK,
    summary="List available scholarship discovery filter values",
)
async def get_scholarship_filters(
    service: Annotated[ScholarshipDiscoveryService, Depends(get_discovery_service)],
    include_stale: Annotated[bool, Query()] = False,
) -> ScholarshipFiltersResponse:
    return await service.get_filter_options(include_stale=include_stale)


@router.get(
    "",
    response_model=ScholarshipListResponse,
    status_code=status.HTTP_200_OK,
    summary="Browse and filter discoverable scholarships",
    description=(
        "Public read-only discovery endpoint over curated scholarship records. "
        "Excludes draft schemes. `income_ceiling` filters schemes whose verified "
        "annual income limit is >= the supplied INR amount."
    ),
)
async def list_scholarships(
    service: Annotated[ScholarshipDiscoveryService, Depends(get_discovery_service)],
    q: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
    education_level: Annotated[EducationLevel | None, Query()] = None,
    coverage: Annotated[Coverage | None, Query()] = None,
    category: Annotated[ScholarshipCategory | None, Query()] = None,
    income_ceiling: Annotated[Decimal | None, Query(ge=0)] = None,
    status_filter: Annotated[DiscoverableStatus | None, Query(alias="status")] = None,
    include_stale: Annotated[bool, Query()] = False,
    sort: Annotated[ScholarshipSortOption, Query()] = ScholarshipSortOption.NAME_ASC,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 20,
) -> ScholarshipListResponse:
    cleaned_q = q.strip() if q and q.strip() else None
    filters = ScholarshipListFilters(
        query=cleaned_q,
        education_level=education_level.value if education_level else None,
        coverage=coverage.value if coverage else None,
        category=category.value if category else None,
        income_ceiling=income_ceiling,
        status=status_filter,
        include_stale=include_stale,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return await service.list_scholarships(filters)


@router.get(
    "/{scholarship_id}",
    response_model=ScholarshipDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve full details for a single discoverable scholarship",
    description=(
        "Returns verified scheme metadata, active eligibility criteria, required "
        "documents, official source provenance, and the Phase C1 evaluation endpoint. "
        "Draft schemes return 404."
    ),
)
async def get_scholarship_detail(
    scholarship_id: Annotated[str, Path(min_length=1, max_length=128)],
    service: Annotated[ScholarshipDiscoveryService, Depends(get_discovery_service)],
) -> ScholarshipDetailResponse:
    return await service.get_scholarship_detail(scholarship_id)


@router.get(
    "/{scholarship_id}/documents",
    response_model=ScholarshipDocumentsResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve deterministic document guidance for a scholarship",
    description=(
        "Returns verified scheme-specific document requirements, conditional notes, "
        "structured application steps, and official source provenance. "
        "Draft or missing schemes return 404. Never requests sensitive document numbers."
    ),
)
async def get_scholarship_documents(
    scholarship_id: Annotated[str, Path(min_length=1, max_length=128)],
    service: Annotated[DocumentGuidanceService, Depends(get_document_service)],
    lang: Annotated[Language, Query()] = Language.EN,
    is_mandatory: Annotated[bool | None, Query()] = None,
) -> ScholarshipDocumentsResponse:
    return await service.get_documents(
        scholarship_id=scholarship_id,
        language=lang,
        is_mandatory=is_mandatory,
    )
