"""Order model for purchase events in live-streaming rooms."""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Order:
    """A purchase order placed during a live-streaming session."""

    order_id: str
    room_id: str
    user_id: str
    product_id: str
    product_name: str
    quantity: int = 1
    unit_price: float = 0.0
    total_amount: float = 0.0
    is_first_order: bool = False
    timestamp: datetime | None = None

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "room_id": self.room_id,
            "user_id": self.user_id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "unit_price": self.unit_price,
            "total_amount": self.total_amount,
            "is_first_order": self.is_first_order,
            "timestamp": self.timestamp.isoformat() if self.timestamp else "",
        }
