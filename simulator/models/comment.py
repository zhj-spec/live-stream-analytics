"""Comment model for live room chat messages."""

from dataclasses import dataclass
from enum import Enum
from datetime import datetime


class CommentSentiment(str, Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


@dataclass
class Comment:
    """A chat comment/message in a live room."""

    comment_id: str
    room_id: str
    user_id: str
    text: str
    timestamp: datetime

    # Optional: linked product if comment mentions a product
    mentions_product: bool = False
    product_id: str = ""

    # Sentiment (set by analysis, not by generator)
    sentiment: CommentSentiment = CommentSentiment.NEUTRAL
    sentiment_score: float = 0.0  # -1.0 to 1.0

    def to_dict(self) -> dict:
        return {
            "comment_id": self.comment_id,
            "room_id": self.room_id,
            "user_id": self.user_id,
            "text": self.text,
            "timestamp": self.timestamp.isoformat(),
            "mentions_product": self.mentions_product,
            "product_id": self.product_id,
            "sentiment": self.sentiment.value,
            "sentiment_score": self.sentiment_score,
        }
