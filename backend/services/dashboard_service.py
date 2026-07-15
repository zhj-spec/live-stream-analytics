"""Dashboard service: merges real-time (Redis) and batch (Hive) data.

Provides a unified view of platform and room metrics by combining:
  - Redis: sub-second real-time snapshots (current viewers, today's GMV)
  - Hive: historical context (yesterday's numbers, week trends)
  - Derived: merged metrics with computed fields
"""

import logging
import time
from datetime import datetime, timezone
from typing import Optional, Any

from backend.services.redis_client import RedisClient
from backend.services.hive_client import HiveClient

logger = logging.getLogger("backend.dashboard")


class DashboardService:
    """Merge real-time and historical data for dashboard responses."""

    def __init__(self, redis_client: RedisClient, hive_client: HiveClient):
        self.redis = redis_client
        self.hive = hive_client

    async def get_platform_overview(self) -> dict:
        """Get platform-wide real-time overview.

        Returns:
            Dict with active_rooms, total_viewers, today_gmv, etc.
        """
        # Try Redis first (real-time)
        cached = await self.redis.get_platform_overview()
        if cached:
            return cached

        # Fallback: build from individual room data
        # This is a simplified fallback; in production the Flink job would
        # aggregate and push to Redis via the platform:overview key
        return {
            "active_rooms": 0,
            "total_viewers": 0,
            "today_gmv": 0.0,
            "today_orders": 0,
            "avg_conversion": 0.0,
            "platform_sentiment": 0.0,
            "top_rooms": [],
            "recent_alerts": [],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def get_room_realtime(self, room_id: str) -> Optional[dict]:
        """Get comprehensive real-time data for a single room.

        Merges Redis (viewers, sales, sentiment, hot products) into one response.

        Args:
            room_id: Room identifier.

        Returns:
            RoomRealtime dict or None if no data available.
        """
        viewers = await self.redis.get_room_viewers(room_id)
        sales = await self.redis.get_room_sales(room_id)
        sentiment = await self.redis.get_room_sentiment(room_id)
        products = await self.redis.get_room_products(room_id, top_n=5)
        alerts = await self.redis.get_recent_alerts(limit=5)

        if not viewers and not sales:
            return None

        result = {
            "room_id": room_id,
            "status": "live",
            "viewers": viewers.get("current_viewers", 0) if viewers else 0,
            "peak_viewers": viewers.get("peak_viewers", 0) if viewers else 0,
            "viewer_growth_rate": viewers.get("viewer_growth_rate", 0) if viewers else 0,
            "avg_watch_seconds": viewers.get("avg_watch_time_seconds", 0) if viewers else 0,
            "total_enters": viewers.get("total_enters", 0) if viewers else 0,
            "gmv": sales.get("gmv", 0.0) if sales else 0.0,
            "order_count": sales.get("order_count", 0) if sales else 0,
            "avg_order_value": sales.get("avg_order_value", 0.0) if sales else 0.0,
            "conversion_rate": sales.get("conversion_rate", 0.0) if sales else 0.0,
            "sentiment_score": sentiment.get("sentiment_score", 0.0) if sentiment else 0.0,
            "positive_ratio": sentiment.get("positive_ratio", 0.0) if sentiment else 0.0,
            "negative_ratio": sentiment.get("negative_ratio", 0.0) if sentiment else 0.0,
            "neutral_ratio": sentiment.get("neutral_ratio", 0.0) if sentiment else 0.0,
            "total_comments": sentiment.get("total_comments", 0) if sentiment else 0,
            "hot_products": [
                {"product_id": pid, "score": score}
                for pid, score in products
            ],
            "recent_alerts": [a for a in alerts if a.get("room_id") == room_id][:5],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        return result

    async def get_hot_products_ranking(self, top_n: int = 20) -> list[dict]:
        """Get current hot products ranking from Redis ZSET."""
        rankings = await self.redis.get_hot_products(top_n)
        return [
            {"rank": i + 1, "product_id": pid, "composite_score": round(score, 4)}
            for i, (pid, score) in enumerate(rankings)
        ]

    async def get_active_alerts(self, limit: int = 50) -> list[dict]:
        """Get recent anomaly alerts."""
        return await self.redis.get_recent_alerts(limit)

    async def build_platform_snapshot(self, active_rooms: list[dict],
                                       alerts: list[dict]) -> dict:
        """Build and cache a platform-level snapshot.

        Called periodically (or by Flink job) to aggregate room metrics
        into a single platform overview.
        """
        total_viewers = sum(r.get("viewers", 0) for r in active_rooms)
        total_gmv = sum(r.get("gmv", 0) for r in active_rooms)
        total_orders = sum(r.get("order_count", 0) for r in active_rooms)

        snapshot = {
            "active_rooms": len(active_rooms),
            "total_viewers": total_viewers,
            "today_gmv": round(total_gmv, 2),
            "today_orders": total_orders,
            "avg_conversion": (
                sum(r.get("conversion_rate", 0) for r in active_rooms) / max(len(active_rooms), 1)
            ),
            "platform_sentiment": (
                sum(r.get("sentiment_score", 0) for r in active_rooms) / max(len(active_rooms), 1)
            ),
            "top_rooms": sorted(active_rooms, key=lambda r: r.get("viewers", 0), reverse=True)[:5],
            "recent_alerts": alerts[:10],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Cache in Redis
        await self.redis.set_platform_overview(snapshot, ttl=5)

        return snapshot
