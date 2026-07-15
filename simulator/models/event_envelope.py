"""Unified event envelope that wraps all event types for Kafka transport."""

from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timezone
from typing import Any
import uuid
import json


class EventType(str, Enum):
    VIEWER_ENTER = "viewer_enter"
    VIEWER_LEAVE = "viewer_leave"
    COMMENT = "comment"
    ORDER = "order"
    PRODUCT_SHOW = "product_show"
    ROOM_START = "room_start"
    ROOM_END = "room_end"


@dataclass
class EventEnvelope:
    """Standard envelope for all events flowing through Kafka.

    This provides a consistent message format regardless of event type,
    making downstream processing uniform and type-safe.
    """

    event_type: EventType
    room_id: str
    user_id: str
    payload: dict[str, Any]
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    source: str = "simulator"
    version: str = "1.0"

    def to_json(self) -> str:
        """Serialize to JSON string for Kafka publishing."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "timestamp": self.timestamp,
            "room_id": self.room_id,
            "user_id": self.user_id,
            "payload": self.payload,
            "source": self.source,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "EventEnvelope":
        return cls(
            event_id=data.get("event_id", str(uuid.uuid4())),
            event_type=EventType(data["event_type"]),
            timestamp=data.get("timestamp", datetime.now(timezone.utc).isoformat()),
            room_id=data["room_id"],
            user_id=data["user_id"],
            payload=data.get("payload", {}),
            source=data.get("source", "unknown"),
            version=data.get("version", "1.0"),
        )

    @classmethod
    def viewer_enter(cls, room_id: str, user_id: str, enter_source: str = "feed",
                     device: str = "android") -> "EventEnvelope":
        return cls(
            event_type=EventType.VIEWER_ENTER,
            room_id=room_id,
            user_id=user_id,
            payload={"enter_source": enter_source, "device": device},
        )

    @classmethod
    def viewer_leave(cls, room_id: str, user_id: str, watch_duration: float,
                     leave_reason: str = "manual") -> "EventEnvelope":
        return cls(
            event_type=EventType.VIEWER_LEAVE,
            room_id=room_id,
            user_id=user_id,
            payload={"watch_duration_seconds": watch_duration, "leave_reason": leave_reason},
        )

    @classmethod
    def comment(cls, room_id: str, user_id: str, comment_id: str, text: str,
                product_id: str = "", mentions_product: bool = False) -> "EventEnvelope":
        return cls(
            event_type=EventType.COMMENT,
            room_id=room_id,
            user_id=user_id,
            payload={
                "comment_id": comment_id, "text": text,
                "product_id": product_id, "mentions_product": mentions_product,
            },
        )

    @classmethod
    def order(cls, room_id: str, user_id: str, order_id: str, product_id: str,
              product_name: str, quantity: int, unit_price: float, total_amount: float,
              is_first_order: bool = False) -> "EventEnvelope":
        return cls(
            event_type=EventType.ORDER,
            room_id=room_id,
            user_id=user_id,
            payload={
                "order_id": order_id, "product_id": product_id,
                "product_name": product_name, "quantity": quantity,
                "unit_price": unit_price, "total_amount": total_amount,
                "is_first_order": is_first_order,
            },
        )

    @classmethod
    def product_show(cls, room_id: str, user_id: str, product_id: str, product_name: str,
                     show_type: str = "intro", duration_seconds: float = 30.0) -> "EventEnvelope":
        return cls(
            event_type=EventType.PRODUCT_SHOW,
            room_id=room_id,
            user_id=user_id,
            payload={
                "product_id": product_id, "product_name": product_name,
                "show_type": show_type, "duration_seconds": duration_seconds,
            },
        )

    @classmethod
    def room_start(cls, room_id: str, user_id: str, host_id: str, host_name: str,
                   category: str, title: str = "", expected_duration: float = 120.0) -> "EventEnvelope":
        return cls(
            event_type=EventType.ROOM_START,
            room_id=room_id,
            user_id=user_id,
            payload={
                "host_id": host_id, "host_name": host_name,
                "category": category, "title": title,
                "expected_duration_minutes": expected_duration,
            },
        )

    @classmethod
    def room_end(cls, room_id: str, user_id: str, end_reason: str,
                 total_duration: float, peak_viewers: int = 0,
                 total_orders: int = 0, total_gmv: float = 0.0) -> "EventEnvelope":
        return cls(
            event_type=EventType.ROOM_END,
            room_id=room_id,
            user_id=user_id,
            payload={
                "end_reason": end_reason,
                "total_duration_seconds": total_duration,
                "peak_viewers": peak_viewers,
                "total_orders": total_orders,
                "total_gmv": total_gmv,
            },
        )
