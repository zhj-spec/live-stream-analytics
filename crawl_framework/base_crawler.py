"""Abstract base class for real live-streaming platform crawlers.

This framework provides the scaffolding for implementing platform-specific
crawlers (Douyin, Kuaishou, Taobao Live, etc.) while the simulator
handles data generation for testing and development.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, AsyncIterator
import asyncio
import time
import logging

logger = logging.getLogger("crawl_framework")


@dataclass
class CrawlConfig:
    """Configuration for a platform crawler."""
    platform_name: str = ""
    api_base_url: str = ""
    ws_endpoint: str = ""
    poll_interval_seconds: float = 5.0
    max_rooms: int = 100
    rate_limit_rps: float = 10.0  # Requests per second
    session_refresh_seconds: int = 3600
    request_timeout_seconds: float = 30.0
    max_retries: int = 3
    retry_backoff_base: float = 1.0


class RateLimiter:
    """Token bucket rate limiter for API calls."""

    def __init__(self, rate: float, burst: int = 10):
        self.rate = rate          # tokens per second
        self.burst = burst        # max tokens
        self.tokens = float(burst)
        self.last_refill = time.monotonic()

    async def acquire(self) -> None:
        """Wait until a token is available."""
        while True:
            now = time.monotonic()
            elapsed = now - self.last_refill
            self.tokens = min(self.burst, self.tokens + elapsed * self.rate)
            self.last_refill = now

            if self.tokens >= 1.0:
                self.tokens -= 1.0
                return

            # Wait for next token
            wait_time = (1.0 - self.tokens) / self.rate
            await asyncio.sleep(wait_time)


class BaseCrawler(ABC):
    """Abstract base for live-streaming platform crawlers.

    Each platform needs its own implementation handling:
    - Authentication (OAuth, QR code, session cookies)
    - Room discovery (search, recommendations, follow lists)
    - Real-time data polling (viewer count, comments, product list)
    - WebSocket connection (if platform supports it)
    """

    def __init__(self, config: CrawlConfig):
        self.config = config
        self.rate_limiter = RateLimiter(config.rate_limit_rps)
        self._running = False
        self._rooms: dict[str, dict] = {}
        self._session_token: Optional[str] = None
        self._session_expires: float = 0

    @abstractmethod
    async def authenticate(self) -> bool:
        """Authenticate with the platform.

        Returns:
            True if authentication succeeded.
        """
        ...

    @abstractmethod
    async def discover_rooms(self, keywords: list[str] | None = None) -> list[dict]:
        """Discover live rooms on the platform.

        Args:
            keywords: Optional search keywords or categories.

        Returns:
            List of room metadata dicts with keys: room_id, title, host_name, etc.
        """
        ...

    @abstractmethod
    async def get_room_info(self, room_id: str) -> dict:
        """Get current room metadata and stats.

        Args:
            room_id: Platform room identifier.

        Returns:
            Room info dict: {viewer_count, like_count, product_list, ...}
        """
        ...

    @abstractmethod
    async def get_comments(self, room_id: str, cursor: str = "") -> tuple[list[dict], str]:
        """Poll recent comments from a room.

        Args:
            room_id: Room identifier.
            cursor: Pagination cursor from previous call.

        Returns:
            Tuple of (comments_list, next_cursor).
        """
        ...

    async def run(self, room_ids: list[str] | None = None) -> AsyncIterator[dict]:
        """Main crawl loop: continuously poll rooms and yield events.

        Args:
            room_ids: Specific rooms to crawl. If None, auto-discover.

        Yields:
            Event dicts in the standard event envelope format.
        """
        if not await self.authenticate():
            logger.error(f"Authentication failed for {self.config.platform_name}")
            return

        if not room_ids:
            discovered = await self.discover_rooms()
            room_ids = [r["room_id"] for r in discovered[:self.config.max_rooms]]

        logger.info(f"Starting crawl for {len(room_ids)} rooms on {self.config.platform_name}")
        self._running = True

        while self._running:
            for room_id in room_ids:
                try:
                    await self.rate_limiter.acquire()
                    events = await self._poll_room(room_id)
                    for event in events:
                        yield event
                except Exception as e:
                    logger.error(f"Error polling room {room_id}: {e}")
                    continue

            await asyncio.sleep(self.config.poll_interval_seconds)

    async def _poll_room(self, room_id: str) -> list[dict]:
        """Poll a single room for updates. Override for custom logic."""
        events = []
        cursor = ""

        try:
            info = await self.get_room_info(room_id)
            if info:
                events.append(self._normalize_room_info(room_id, info))

            comments, cursor = await self.get_comments(room_id, cursor)
            for comment in comments:
                events.append(self._normalize_comment(room_id, comment))

        except Exception:
            raise

        return events

    def _normalize_room_info(self, room_id: str, info: dict) -> dict:
        """Convert platform-specific room info to standard format."""
        return {
            "event_type": "room_info",
            "timestamp": datetime.now().isoformat(),
            "room_id": room_id,
            "user_id": "",
            "payload": info,
            "source": self.config.platform_name,
        }

    def _normalize_comment(self, room_id: str, comment: dict) -> dict:
        """Convert platform-specific comment to standard format."""
        return {
            "event_type": "comment",
            "timestamp": datetime.now().isoformat(),
            "room_id": room_id,
            "user_id": comment.get("user_id", ""),
            "payload": comment,
            "source": self.config.platform_name,
        }

    async def stop(self) -> None:
        """Stop the crawl loop."""
        self._running = False
        logger.info(f"Crawler stopped for {self.config.platform_name}")
