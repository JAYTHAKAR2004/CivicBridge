"""Deterministic Document Guidance service (Phase C4).

Reads authoritative scheme document requirements from Scholarship Services DB
only. Never accesses Citizen Portal checklist tables, never accepts uploads, and
never requests sensitive document numbers (Aadhaar, PAN, bank account).
"""

from datetime import UTC, datetime

from app.core.exceptions import AppError
from app.repositories.scholarship_repository import (
    DiscoveryDocumentRow,
    ScholarshipDiscoveryRepository,
)
from app.schemas.documents import DocumentGuidanceItemSchema, ScholarshipDocumentsResponse
from app.services.discovery_service import _compute_staleness, _to_source_schema
from shared.common.enums import Language

_DOCUMENT_DISCLAIMER = (
    "Document guidance is compiled from cited official sources for preparation only. "
    "CivicBridge never requests Aadhaar, PAN, or bank account numbers to view guidance "
    "and does not accept document uploads. Verify current requirements on the official portal."
)


def _localize_document_name(
    row: DiscoveryDocumentRow, language: Language
) -> tuple[str, bool]:
    localized = row.localized_names.get(language.value)
    if isinstance(localized, str) and localized.strip():
        return localized.strip(), False
    if language is Language.EN:
        return row.document_name, False
    return row.document_name, True


class DocumentGuidanceService:
    """Coordinates read-only document requirement lookup and safe localization."""

    def __init__(self, repository: ScholarshipDiscoveryRepository) -> None:
        self._repository = repository

    async def get_documents(
        self,
        *,
        scholarship_id: str,
        language: Language = Language.EN,
        is_mandatory: bool | None = None,
    ) -> ScholarshipDocumentsResponse:
        row = await self._repository.get_scholarship_documents(scholarship_id)
        if row is None:
            raise AppError(
                code="SCHOLARSHIP_NOT_FOUND",
                message="Scholarship not found.",
                status_code=404,
                retryable=False,
            )

        selected_rows = [
            doc
            for doc in row.documents
            if is_mandatory is None or doc.is_mandatory is is_mandatory
        ]
        # Deterministic ordering: mandatory first, then alphabetical by English name & code.
        selected_rows.sort(
            key=lambda d: (not d.is_mandatory, d.document_name.casefold(), d.document_code)
        )

        items: list[DocumentGuidanceItemSchema] = []
        mandatory_count = 0
        optional_count = 0
        for doc in selected_rows:
            doc_name, fallback = _localize_document_name(doc, language)
            if doc.is_mandatory:
                mandatory_count += 1
            else:
                optional_count += 1
            items.append(
                DocumentGuidanceItemSchema(
                    document_code=doc.document_code,
                    document_name=doc_name,
                    description=doc.purpose,
                    is_mandatory=doc.is_mandatory,
                    condition_note=doc.condition_note,
                    # Not stored in scholarship_documents schema; never fabricate.
                    issuing_authority=None,
                    accepted_formats=None,
                    instructions=None,
                    official_instruction_ref=doc.official_instruction_ref,
                    source_reference=doc.source_reference,
                    last_verified_at=doc.last_verified_at,
                    translation_fallback=fallback,
                )
            )

        now = datetime.now(UTC)
        is_stale, staleness_warning = _compute_staleness(
            row.verification_status, row.last_verified_at, now
        )

        return ScholarshipDocumentsResponse(
            scholarship_id=row.scheme_code,
            scheme_name=row.name,
            official_application_url=row.official_application_url,
            application_steps=row.application_steps,
            documents=items,
            total_documents=len(items),
            mandatory_count=mandatory_count,
            optional_count=optional_count,
            official_sources=[_to_source_schema(s) for s in row.official_sources],
            verification_status=row.verification_status,
            is_stale=is_stale,
            staleness_warning=staleness_warning,
            last_verified_at=row.last_verified_at,
            language=language,
            disclaimer=_DOCUMENT_DISCLAIMER,
        )
