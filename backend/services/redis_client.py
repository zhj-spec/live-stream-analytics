"""Async Redis client for real-time data.

Redis Key Design:
  - room:{room_id}:viewers:latest     -> JSON snapshot of viewer metrics
  - room:{room_id}:sales:latest       -> JSON snapshot of sales metrics
  - room:{room_id}:sentiment:latest   -> JSON sentiment snapshot
  - room:{room_id}:gmv:today          -> INCR daily running GMV
  - room:{room_id}:products:hot       -> ZSET product_id -> score
  - hot_products:realtime             -> ZSET global product ranking
  - platform:overview                 -> JSON platform aggregation
"""

import json
import logging
from typing import Any, Optional

import redis.asyncio as aioredis

from backend.config import RedisSettings, get_settings

logger = logging.getLogger("backend.redis")


class RedisClient:
    """Async Redis client wrapper for real-time metric storage and retrieval."""

    def __init__(self, settings: Optional[RedisSettings] = None):
        self.settings = settings or get_settings().redis
        self._client: Optional[aioredis.Redis] = None

    async def connect(self) -> None:
        """Create Redis connection pool."""
        try:
            self._client = aioredis.Redis(
                host=self.settings.host,
                port=self.settings.port,
                password=self.settings.password or None,
                db=self.settings.db,
                max_connections=self.settings.max_connections,
                socket_timeout=self.settings.socket_timeout,
                socket_connect_timeout=self.settings.socket_connect_timeout,
                decode_responses=True,
                socket_keepalive=True,
                retry_on_timeout=True,
            )
            await self._client.ping()
            logger.info(f"Connected to Redis at {self.settings.host}:{self.settings.port}")
        except Exception as e:
            self._client = None
            raise ConnectionError(f"Redis unavailable: {e}")

    async def disconnect(self) -> None:
        """Close Redis connection."""
        if self._client:
            await self._client.close()
            logger.info("Redis connection closed")

    @property
    def client(self) -> aioredis.Redis:
        if not self._client:
            raise RuntimeError("Redis client not connected")
        return self._client

    # ---- Room Metrics ----

    async def set_room_viewers(self, room_id: str, data: dict, ttl: int = 30) -> None:
        """Cache room viewer metrics."""
        key = f"room:{room_id}:viewers:latest"
        await self.client.setex(key, ttl, json.dumps(data, ensure_ascii=False))

    async def get_room_viewers(self, room_id: str) -> Optional[dict]:
        """Get cached room viewer metrics."""
        key = f"room:{room_id}:viewers:latest"
        raw = await self.client.get(key)
        return json.loads(raw) if raw else None

    async def set_room_sales(self, room_id: str, data: dict, ttl: int = 30) -> None:
        """Cache room sales metrics."""
        key = f"room:{room_id}:sales:latest"
        await self.client.setex(key, ttl, json.dumps(data, ensure_ascii=False))

    async def get_room_sales(self, room_id: str) -> Optional[dict]:
        key = f"room:{room_id}:sales:latest"
        raw = await self.client.get(key)
        return json.loads(raw) if raw else None

    async def set_room_sentiment(self, room_id: str, data: dict, ttl: int = 30) -> None:
        """Cache room sentiment metrics."""
        key = f"room:{room_id}:sentiment:latest"
        await self.client.setex(key, ttl, json.dumps(data, ensure_ascii=False))

    async def get_room_sentiment(self, room_id: str) -> Optional[dict]:
        key = f"room:{room_id}:sentiment:latest"
        raw = await self.client.get(key)
        return json.loads(raw) if raw else None

    # ---- Room Running GMV ----

    async def incr_room_gmv(self, room_id: str, amount: float) -> float:
        """Increment today's GMV for a room."""
        key = f"room:{room_id}:gmv:today"
        return await self.client.incrbyfloat(key, amount)

    async def get_room_gmv_today(self, room_id: str) -> float:
        key = f"room:{room_id}:gmv:today"
        raw = await self.client.get(key)
        return float(raw) if raw else 0.0

    # ---- Hot Products (ZSET) ----

    async def update_hot_product(self, product_id: str, score: float) -> None:
        """Update product ranking score."""
        await self.client.zadd("hot_products:realtime", {product_id: score})

    async def get_hot_products(self, top_n: int = 20) -> list[tuple[str, float]]:
        """Get top-N hot products."""
        results = await self.client.zrevrange(
            "hot_products:realtime", 0, top_n - 1, withscores=True
        )
        return results

    async def update_room_products(self, room_id: str, product_id: str,
                                    score: float) -> None:
        """Update room-local product ranking."""
        key = f"room:{room_id}:products:hot"
        await self.client.zadd(key, {product_id: score})

    async def get_room_products(self, room_id: str, top_n: int = 10) -> list[tuple[str, float]]:
        key = f"room:{room_id}:products:hot"
        results = await self.client.zrevrange(key, 0, top_n - 1, withscores=True)
        return results

    # ---- Platform Overview ----

    async def set_platform_overview(self, data: dict, ttl: int = 5) -> None:
        """Cache platform-level overview snapshot."""
        await self.client.setex(
            "platform:overview", ttl, json.dumps(data, ensure_ascii=False)
        )

    async def get_platform_overview(self) -> Optional[dict]:
        raw = await self.client.get("platform:overview")
        return json.loads(raw) if raw else None

    # ---- Alerts ----

    async def add_alert(self, alert: dict, ttl: int = 3600) -> None:
        """Store a recent alert."""
        key = f"alerts:recent:{alert.get('room_id', 'global')}"
        await self.client.lpush(key, json.dumps(alert, ensure_ascii=False))
        await self.client.ltrim(key, 0, 99)
        await self.client.expire(key, ttl)

    async def get_recent_alerts(self, limit: int = 20) -> list[dict]:
        """Get recent alerts across all rooms."""
        keys = await self.client.keys("alerts:recent:*")
        alerts = []
        for key in keys[:10]:  # Limit to avoid perf issues
            raw_list = await self.client.lrange(key, 0, limit - 1)
            alerts.extend(json.loads(r) for r in raw_list)
        alerts.sort(key=lambda a: a.get("detected_at", ""), reverse=True)
        return alerts[:limit]

    # ---- Utility ----

    async def ping(self) -> bool:
        """Check Redis connectivity."""
        if not self._client:
            return False
        try:
            return await self._client.ping()
        except Exception:
            return False
