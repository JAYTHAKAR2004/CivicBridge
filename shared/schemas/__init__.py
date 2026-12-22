"""Canonical Pydantic v2 schemas shared across CivicBridge services."""

from shared.schemas.common import (
    ErrorBody,
    ErrorDetail,
    ErrorEnvelope,
    HealthResponse,
    PaginatedResponse,
    PaginationMeta,
    ReadinessResponse,
)
from shared.schemas.scholarship import (
    ApplicationStep,
    ConditionOutcome,
    DocumentItem,
    EligibilityResult,
    SchemeSummary,
)

__all__ = [
    "ApplicationStep",
    "ConditionOutcome",
    "DocumentItem",
    "EligibilityResult",
    "ErrorBody",
    "ErrorDetail",
    "ErrorEnvelope",
    "HealthResponse",
    "PaginatedResponse",
    "PaginationMeta",
    "ReadinessResponse",
    "SchemeSummary",
]
