"""Common reusable Pydantic schemas."""

from datetime import datetime
from typing import Any, Generic, TypeVar, Optional

from pydantic import BaseModel, Field


class HealthStatus(BaseModel):
    """Health check response."""
    status: str = "healthy"
    version: str = "1.0.0"
    uptime_seconds: float = 0
    environment: str = "development"
    timestamp: datetime = Field(default_factory=datetime.now)


class ErrorResponse(BaseModel):
    """RFC 7807 error response."""
    type: str = "about:blank"
    title: str = ""
    status: int = 500
    detail: str = ""
    error_code: str = ""
    instance: str = ""


class PaginationParams(BaseModel):
    """Standard pagination query parameters."""
    page: int = Field(default=1, ge=1, description="Page number (1-indexed)")
    size: int = Field(default=20, ge=1, le=100, description="Items per page")
    sort_by: str = Field(default="created_at", description="Field to sort by")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$")


T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response wrapper."""
    items: list[T] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    size: int = 20
    pages: int = 0
    has_next: bool = False
    has_prev: bool = False


class MetricPoint(BaseModel):
    """A single time-series data point."""
    timestamp: str = ""
    value: float = 0.0
    label: str = ""


class KeyValuePair(BaseModel):
    """Simple key-value pair."""
    key: str = ""
    value: Any = None
