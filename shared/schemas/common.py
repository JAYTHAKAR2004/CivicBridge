"""Common API envelope, pagination, and health schemas."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class StrictBaseModel(BaseModel):
    """Base Pydantic model rejecting unexpected fields."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)


class ErrorDetail(StrictBaseModel):
    field: str | None = None
    issue: str


class ErrorBody(StrictBaseModel):
    code: str
    message: str
    details: list[ErrorDetail] | dict[str, Any] | None = None
    request_id: str
    retryable: bool = False


class ErrorEnvelope(StrictBaseModel):
    error: ErrorBody


class PaginationMeta(StrictBaseModel):
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=50)
    total_items: int = Field(ge=0)
    total_pages: int = Field(ge=0)


class PaginatedResponse(StrictBaseModel, Generic[T]):
    items: list[T]
    pagination: PaginationMeta


class HealthResponse(StrictBaseModel):
    status: str = "ok"
    service: str


class ReadinessResponse(StrictBaseModel):
    status: str
    service: str
    checks: dict[str, str]
