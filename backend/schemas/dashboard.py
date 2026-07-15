"""Dashboard real-time data schemas."""

from typing import Optional

from pydantic import BaseModel, Field


class PlatformOverview(BaseModel):
    """Platform-wide real-time snapshot."""
    active_rooms: int = 0
    total_viewers: int = 0
    today_gmv: float = 0.0
    today_orders: int = 0
    avg_conversion: float = 0.0
    platform_sentiment: float = 0.0
    top_rooms: list["RoomBrief"] = Field(default_factory=list)
    recent_alerts: list["AlertBrief"] = Field(default_factory=list)
    timestamp: str = ""


class RoomBrief(BaseModel):
    """Brief room info for listings."""
    room_id: str = ""
    room_name: str = ""
    host_name: str = ""
    category: str = ""
    viewers: int = 0
    gmv: float = 0.0
    status: str = "live"


class AlertBrief(BaseModel):
    """Brief alert info."""
    alert_id: str = ""
    room_id: str = ""
    alert_type: str = ""
    severity: str = "info"
    description: str = ""
    detected_at: str = ""


class RoomRealtime(BaseModel):
    """Single room real-time data."""
    room_id: str = ""
    room_name: str = ""
    host_name: str = ""
    category: str = ""
    status: str = "live"
    viewers: int = 0
    peak_viewers: int = 0
    viewer_growth_rate: float = 0.0
    gmv: float = 0.0
    order_count: int = 0
    avg_order_value: float = 0.0
    conversion_rate: float = 0.0
    sentiment_score: float = 0.0
    positive_ratio: float = 0.0
    negative_ratio: float = 0.0
    neutral_ratio: float = 0.0
    hot_products: list["HotProductItem"] = Field(default_factory=list)
    recent_comments: list["CommentItem"] = Field(default_factory=list)
    viewer_history: list[dict] = Field(default_factory=list)
    timestamp: str = ""


class HotProductItem(BaseModel):
    """Hot product ranking item."""
    rank: int = 0
    product_id: str = ""
    product_name: str = ""
    category: str = ""
    price: float = 0.0
    sales_volume: int = 0
    gmv: float = 0.0
    sentiment_score: float = 0.0
    composite_score: float = 0.0


class CommentItem(BaseModel):
    """Recent comment item."""
    comment_id: str = ""
    user_nickname: str = ""
    text: str = ""
    sentiment: str = "neutral"
    timestamp: str = ""


class WSMessage(BaseModel):
    """WebSocket message frame."""
    type: str = ""  # metric_update, alert, room_status, comment
    channel: str = ""  # platform, room:{id}
    timestamp: str = ""
    data: dict = Field(default_factory=dict)
