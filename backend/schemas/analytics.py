"""Historical analytics query/response schemas."""

from typing import Optional
from datetime import datetime

from pydantic import BaseModel, Field


class TimeSeriesQuery(BaseModel):
    """Query parameters for time-series data."""
    room_id: Optional[str] = None
    product_id: Optional[str] = None
    category: Optional[str] = None
    start: Optional[str] = None  # ISO 8601
    end: Optional[str] = None
    granularity: str = Field(default="hour", pattern="^(minute|hour|day)$")
    limit: int = Field(default=100, ge=1, le=1000)


class ViewerTimeSeriesResponse(BaseModel):
    """Viewer metrics time series."""
    series: list[dict] = Field(default_factory=list)
    summary: dict = Field(default_factory=dict)


class SalesTimeSeriesResponse(BaseModel):
    """Sales metrics time series."""
    series: list[dict] = Field(default_factory=list)
    summary: dict = Field(default_factory=dict)


class SentimentTimeSeriesResponse(BaseModel):
    """Sentiment time series."""
    series: list[dict] = Field(default_factory=list)
    summary: dict = Field(default_factory=dict)


class ProductRankingResponse(BaseModel):
    """Product performance ranking."""
    products: list[dict] = Field(default_factory=list)
    total_count: int = 0
    query_params: dict = Field(default_factory=dict)


class RoomPerformanceResponse(BaseModel):
    """Room performance list."""
    rooms: list[dict] = Field(default_factory=list)
    total_count: int = 0
    query_params: dict = Field(default_factory=dict)


class FunnelResponse(BaseModel):
    """Conversion funnel data."""
    steps: list[dict] = Field(default_factory=list)
    overall_conversion: float = 0.0
