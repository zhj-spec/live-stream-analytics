"""Room model representing a live-streaming room."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from datetime import datetime


class RoomStatus(str, Enum):
    """Current status of a live room."""
    SCHEDULED = "scheduled"
    LIVE = "live"
    ENDED = "ended"
    PAUSED = "paused"


class RoomCategory(str, Enum):
    """Product category of a live room."""
    FASHION = "fashion"
    FOOD = "food"
    ELECTRONICS = "electronics"
    BEAUTY = "beauty"
    HOME = "home"
    SPORTS = "sports"
    BABY = "baby"
    BOOKS = "books"
    AUTO = "auto"
    JEWELRY = "jewelry"
    HEALTH = "health"
    GENERAL = "general"


@dataclass
class Room:
    """A live-streaming room with host and category information."""

    room_id: str
    room_name: str
    host_id: str
    host_name: str
    category: RoomCategory
    platform: str = "simulated_platform"
    status: RoomStatus = RoomStatus.SCHEDULED
    title: str = ""
    tags: list[str] = field(default_factory=list)
    follower_count: int = 0
    avg_viewers_historical: int = 0
    avg_gmv_historical: float = 0.0

    # Timing
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    expected_duration_minutes: float = 120.0

    # Runtime metrics (updated during simulation)
    current_viewers: int = 0
    peak_viewers: int = 0
    total_enters: int = 0
    total_leaves: int = 0
    total_orders: int = 0
    total_gmv: float = 0.0
    total_comments: int = 0

    # Product catalog for this room
    product_ids: list[str] = field(default_factory=list)

    @property
    def is_live(self) -> bool:
        return self.status == RoomStatus.LIVE

    @property
    def conversion_rate(self) -> float:
        if self.total_enters == 0:
            return 0.0
        return self.total_orders / self.total_enters

    def to_dict(self) -> dict:
        return {
            "room_id": self.room_id,
            "room_name": self.room_name,
            "host_id": self.host_id,
            "host_name": self.host_name,
            "category": self.category.value,
            "platform": self.platform,
            "status": self.status.value,
            "title": self.title,
            "tags": self.tags,
            "follower_count": self.follower_count,
            "avg_viewers_historical": self.avg_viewers_historical,
            "avg_gmv_historical": self.avg_gmv_historical,
            "current_viewers": self.current_viewers,
            "peak_viewers": self.peak_viewers,
            "total_enters": self.total_enters,
            "total_gmv": self.total_gmv,
        }
