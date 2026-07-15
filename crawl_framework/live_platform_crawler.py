"""Real live-streaming platform crawler framework.

Plugin-based architecture for crawling multiple platforms:
- Douyin (抖音)
- Kuaishou (快手)
- Taobao Live (淘宝直播)
- Bilibili Live (B站直播)

Each platform has its own extractor that handles DOM parsing and data normalization.
The crawler feeds real-time data into the Kafka pipeline for downstream processing.

Usage:
    from crawl_framework.live_platform_crawler import LiveCrawlerManager
    manager = LiveCrawlerManager()
    await manager.start_monitoring("https://live.douyin.com/123456789")
"""

import asyncio
import json
import logging
import re
import time
import uuid
import hashlib
import hmac
import base64
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, AsyncIterator
from urllib.parse import urlparse, parse_qs

logger = logging.getLogger("crawler.real")


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class LiveRoomInfo:
    """Standardized live room information extracted from any platform."""
    room_id: str
    platform: str
    room_name: str = ""
    host_name: str = ""
    host_id: str = ""
    category: str = ""
    viewer_count: int = 0
    like_count: int = 0
    status: str = "unknown"  # live, ended, offline
    tags: list[str] = field(default_factory=list)
    products: list[dict] = field(default_factory=list)
    raw_url: str = ""
    thumbnail: str = ""


@dataclass
class LiveComment:
    """Standardized comment from any platform."""
    comment_id: str
    user_id: str
    user_name: str
    text: str
    timestamp: str
    user_avatar: str = ""
    user_level: int = 0


@dataclass
class LiveProduct:
    """Product being sold in a live room."""
    product_id: str
    product_name: str
    price: float = 0.0
    original_price: float = 0.0
    sales_count: int = 0
    image_url: str = ""
    category: str = ""


# ============================================================================
# Platform Configuration
# ============================================================================

PLATFORM_CONFIG = {
    "douyin": {
        "name": "抖音",
        "base_url": "https://live.douyin.com",
        "room_pattern": r"live\.douyin\.com/(\d+)",
        "api_endpoints": {
            "room_info": "https://live.douyin.com/webcast/room/web/enter/?web_rid={room_id}",
            "comments": "",  # WebSocket only
        },
        "requires_auth": False,
        "use_websocket": True,
    },
    "kuaishou": {
        "name": "快手",
        "base_url": "https://live.kuaishou.com",
        "room_pattern": r"live\.kuaishou\.com/u/(\w+)",
        "api_endpoints": {
            "room_info": "https://live.kuaishou.com/live_api/room/info?principalId={room_id}",
        },
        "requires_auth": False,
        "use_websocket": True,
    },
    "taobao": {
        "name": "淘宝直播",
        "base_url": "https://h5.m.taobao.com/taolive",
        "room_pattern": r"taolive.*taobao.*[?&]id=(\d+)",
        "api_endpoints": {
            "room_info": "",
        },
        "requires_auth": True,
        "use_websocket": False,
    },
    "bilibili": {
        "name": "B站直播",
        "base_url": "https://live.bilibili.com",
        "room_pattern": r"live\.bilibili\.com/(\d+)",
        "api_endpoints": {
            "room_info": "https://api.live.bilibili.com/room/v1/Room/get_info?room_id={room_id}",
            "user_info": "https://api.live.bilibili.com/live_user/v1/Master/info?uid={uid}",
            "comments": "https://api.live.bilibili.com/xlive/web-room/v1/dM/gethistory?roomid={room_id}",
        },
        "requires_auth": False,
        "use_websocket": False,
        "headers": {
            "Referer": "https://live.bilibili.com/",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        },
    },
}


# ============================================================================
# Platform Extractor Interface
# ============================================================================

class PlatformExtractor(ABC):
    """Abstract base for platform-specific data extraction.

    Each supported platform implements this interface to handle:
    - Room ID extraction from URLs
    - Room info normalization
    - Comment parsing
    - Product list extraction
    """

    platform: str = ""

    @abstractmethod
    async def extract_room_id(self, url_or_id: str) -> Optional[str]:
        """Parse a room ID from URL or raw ID string."""
        ...

    @abstractmethod
    async def fetch_room_info(self, room_id: str,
                              session: object) -> Optional[LiveRoomInfo]:
        """Fetch and parse room information."""
        ...

    @abstractmethod
    async def fetch_comments(self, room_id: str,
                             session: object) -> list[LiveComment]:
        """Fetch recent comments from the room."""
        ...

    @abstractmethod
    async def fetch_products(self, room_id: str,
                              session: object) -> list[LiveProduct]:
        """Fetch product list for the room."""
        ...

    def normalize_category(self, raw_category: str) -> str:
        """Map platform-specific category to standard categories."""
        return raw_category


# ============================================================================
# Bilibili Extractor (most accessible API)
# ============================================================================

class BilibiliExtractor(PlatformExtractor):
    """Bilibili live room data extractor.

    Bilibili has relatively open APIs that work without authentication
    for basic room info and comment history, making it a good starting point.
    """

    platform = "bilibili"
    API_ROOM_INFO = "https://api.live.bilibili.com/room/v1/Room/get_info"
    API_USER_INFO = "https://api.live.bilibili.com/live_user/v1/Master/info"
    API_COMMENTS = "https://api.live.bilibili.com/xlive/web-room/v1/dM/gethistory"
    API_ROOM_PLAY = "https://api.live.bilibili.com/xlive/web-room/v2/index/getRoomPlayInfo"

    BH3_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Referer": "https://live.bilibili.com/",
        "Origin": "https://live.bilibili.com",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }

    BILIBILI_CATEGORY_MAP = {
        "网游": "electronics",
        "手游": "electronics",
        "单机游戏": "electronics",
        "娱乐": "general",
        "电台": "books",
        "绘画": "general",
        "学习": "books",
        "生活": "home",
        "购物": "general",
    }

    async def extract_room_id(self, url_or_id: str) -> Optional[str]:
        """Extract bilibili room ID from URL or raw number."""
        # Raw number
        if url_or_id.isdigit():
            return url_or_id

        # URL pattern: live.bilibili.com/12345 or b23.tv/xxxxx
        patterns = [
            r"live\.bilibili\.com/(\d+)",
            r"bilibili\.com/(\d+)",
            r"room[/-](\d+)",
        ]
        for pattern in patterns:
            m = re.search(pattern, url_or_id)
            if m:
                return m.group(1)

        return None

    async def fetch_room_info(self, room_id: str,
                              session: object) -> Optional[LiveRoomInfo]:
        """Fetch room info from Bilibili API."""
        import aiohttp

        try:
            async with session.get(
                self.API_ROOM_INFO,
                params={"room_id": room_id},
                headers=self.BH3_HEADERS,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                data = await resp.json()

            if data.get("code") != 0:
                logger.warning(f"Bilibili API error for room {room_id}: {data.get('message')}")
                return None

            # Bilibili API returns room data directly in 'data', not 'data.room_info'
            room_data = data.get("data", {})
            uid = room_data.get("uid", 0)

            # Fetch host info
            host_name = "未知主播"
            if uid:
                try:
                    async with session.get(
                        self.API_USER_INFO,
                        params={"uid": uid},
                        headers=self.BH3_HEADERS,
                        timeout=aiohttp.ClientTimeout(total=10),
                    ) as resp:
                        user_data = await resp.json()
                    if user_data.get("code") == 0:
                        host_name = user_data["data"]["info"]["uname"]
                except Exception:
                    pass

            raw_category = room_data.get("parent_area_name", "")
            category = self._map_category(raw_category)

            return LiveRoomInfo(
                room_id=str(room_data.get("room_id", room_id)),
                platform="bilibili",
                room_name=room_data.get("title", ""),
                host_name=host_name,
                host_id=str(uid),
                category=category,
                viewer_count=room_data.get("online", 0),
                status="live" if room_data.get("live_status") == 1 else "offline",
                tags=room_data.get("tags", "").split(",") if room_data.get("tags") else [],
                raw_url=f"https://live.bilibili.com/{room_data.get('short_id', room_id) or room_id}",
                thumbnail=room_data.get("user_cover", ""),
            )

        except Exception as e:
            logger.error(f"Bilibili fetch error for room {room_id}: {e}")
            return None

    async def fetch_comments(self, room_id: str,
                             session: object) -> list[LiveComment]:
        """Fetch recent danmaku/comments from Bilibili room."""
        import aiohttp

        try:
            async with session.get(
                self.API_COMMENTS,
                params={"roomid": room_id},
                headers=self.BH3_HEADERS,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                data = await resp.json()

            if data.get("code") != 0:
                return []

            comments = []
            rooms = data.get("data", {}).get("room", [])
            for msg in (rooms or []):
                comments.append(LiveComment(
                    comment_id=f"bili_{msg.get('timeline', '')}_{msg.get('uid', '')}",
                    user_id=str(msg.get("uid", "")),
                    user_name=msg.get("nickname", "匿名用户"),
                    text=msg.get("text", ""),
                    timestamp=msg.get("timeline", datetime.now(timezone.utc).isoformat()),
                    user_avatar=msg.get("avatar", ""),
                ))

            return comments
        except Exception as e:
            logger.debug(f"Bilibili comments error: {e}")
            return []

    async def fetch_products(self, room_id: str,
                              session: object) -> list[LiveProduct]:
        """Bilibili shopping products (if room has shopping enabled)."""
        # Bilibili shopping requires different API; return empty for now
        return []

    def _map_category(self, raw: str) -> str:
        for key, val in self.BILIBILI_CATEGORY_MAP.items():
            if key in raw:
                return val
        return "general"


# ============================================================================
# Douyin Extractor (via page scraping)
# ============================================================================

class DouyinExtractor(PlatformExtractor):
    """Douyin (抖音) live room data extractor.

    Douyin requires:
    - Cookie/token for API access (can be obtained from browser)
    - WebSocket for real-time comments
    - API signing for some endpoints

    For now, this uses page-level scraping of public share links.
    For full functionality, provide a valid Douyin cookie.
    """

    platform = "douyin"
    API_ENTER_ROOM = "https://live.douyin.com/webcast/room/web/enter/"

    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/131.0.0.0 Safari/537.36",
        "Referer": "https://live.douyin.com/",
        "Accept": "application/json",
    }

    def __init__(self, cookie: str = ""):
        self.cookie = cookie

    async def extract_room_id(self, url_or_id: str) -> Optional[str]:
        """Extract Douyin room ID."""
        if url_or_id.isdigit() and len(url_or_id) > 10:
            return url_or_id

        patterns = [
            r"live\.douyin\.com/(\d+)",
            r"douyin\.com/user/([\w-]+).*room",
            r"webcast.*room_id=(\d+)",
        ]
        for pattern in patterns:
            m = re.search(pattern, url_or_id)
            if m:
                return m.group(1)

        return url_or_id  # Return as-is if no pattern match

    async def fetch_room_info(self, room_id: str,
                              session: object) -> Optional[LiveRoomInfo]:
        """Fetch Douyin room info via API (requires cookie)."""
        import aiohttp

        headers = dict(self.HEADERS)
        if self.cookie:
            headers["Cookie"] = self.cookie

        try:
            async with session.get(
                f"{self.API_ENTER_ROOM}?web_rid={room_id}&aid=6383&live_id=1",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                data = await resp.json()

            if data.get("status_code") != 0:
                logger.warning(f"Douyin API error: {data.get('status_msg')}")
                return None

            room = data.get("data", {}).get("room", {})
            owner = data.get("data", {}).get("owner", {})

            return LiveRoomInfo(
                room_id=room_id,
                platform="douyin",
                room_name=room.get("title", ""),
                host_name=owner.get("nickname", "未知主播"),
                host_id=str(owner.get("id_str", "")),
                category=room.get("room_tag", "general"),
                viewer_count=room.get("user_count_str", "0"),
                status="live" if room.get("status") == 2 else "offline",
                raw_url=f"https://live.douyin.com/{room_id}",
                thumbnail=room.get("cover", {}).get("url_list", [""])[0] if room.get("cover") else "",
            )

        except Exception as e:
            logger.error(f"Douyin fetch error: {e}")
            return None

    async def fetch_comments(self, room_id: str,
                             session: object) -> list[LiveComment]:
        """Douyin comments require WebSocket connection. Not implemented in REST mode."""
        return []

    async def fetch_products(self, room_id: str,
                              session: object) -> list[LiveProduct]:
        """Douyin shopping cart items."""
        return []


# ============================================================================
# Crawler Manager
# ============================================================================

class LiveCrawlerManager:
    """Manages real-time crawling for multiple live rooms across platforms.

    Features:
    - Auto-detect platform from URL
    - Concurrent crawling of multiple rooms
    - Periodic polling for room info and comments
    - Data normalization into EventEnvelope format
    - Integration with Kafka pipeline via callback
    """

    def __init__(self):
        self._extractors: dict[str, PlatformExtractor] = {}
        self._monitored_rooms: dict[str, dict] = {}  # room_key -> room config
        self._running = False
        self._tasks: dict[str, asyncio.Task] = {}
        self._event_callbacks: list[callable] = []
        self._session: Optional[object] = None

        # Register default extractors
        self.register_extractor(BilibiliExtractor())
        self.register_extractor(DouyinExtractor())

    def register_extractor(self, extractor: PlatformExtractor) -> None:
        """Register a platform extractor."""
        self._extractors[extractor.platform] = extractor

    def on_event(self, callback: callable) -> None:
        """Register a callback for events (event -> None)."""
        self._event_callbacks.append(callback)

    async def start(self) -> None:
        """Initialize HTTP session."""
        import aiohttp
        self._session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=15),
            connector=aiohttp.TCPConnector(limit=20),
        )
        self._running = True
        logger.info("Crawler manager started")

    async def stop(self) -> None:
        """Stop all monitoring tasks and close session."""
        self._running = False
        for task in self._tasks.values():
            task.cancel()
        self._tasks.clear()

        if self._session:
            await self._session.close()
            self._session = None
        logger.info("Crawler manager stopped")

    def detect_platform(self, url_or_id: str) -> Optional[str]:
        """Auto-detect which platform a URL belongs to."""
        if not url_or_id:
            return None

        lowered = url_or_id.lower()

        platform_patterns = [
            ("bilibili", r"bilibili\.com|b23\.tv"),
            ("douyin", r"douyin\.com|iesdouyin\.com"),
            ("kuaishou", r"kuaishou\.com|chenzhongtech\.com"),
            ("taobao", r"taobao\.com|taolive"),
        ]

        for platform, pattern in platform_patterns:
            if re.search(pattern, lowered):
                return platform

        # If it's just a number, try common patterns
        if url_or_id.isdigit():
            length = len(url_or_id)
            if length <= 8:
                return "bilibili"  # Bilibili room IDs: 1-8 digits
            else:
                return "douyin"    # Douyin room IDs: typically 15+ digits

        return None

    async def start_monitoring(self, url_or_id: str,
                                platform: Optional[str] = None,
                                poll_interval: float = 10.0,
                                douyin_cookie: str = "") -> str:
        """Start monitoring a live room.

        Args:
            url_or_id: Room URL or ID string.
            platform: Force a specific platform. Auto-detected if None.
            poll_interval: Seconds between polling cycles.
            douyin_cookie: Cookie string for Douyin authentication.

        Returns:
            Room key used for tracking (platform:room_id).

        Raises:
            ValueError: If platform cannot be determined or room ID extraction fails.
        """
        if not platform:
            platform = self.detect_platform(url_or_id)

        if not platform:
            raise ValueError(f"无法识别平台，请手动选择。URL: {url_or_id}")

        extractor = self._extractors.get(platform)
        if not extractor:
            raise ValueError(f"不支持的平台: {platform}。已支持的平台: {list(self._extractors.keys())}")

        room_id = await extractor.extract_room_id(url_or_id)
        if not room_id:
            raise ValueError(f"无法从输入中提取直播间ID: {url_or_id}")

        room_key = f"{platform}:{room_id}"

        if room_key in self._monitored_rooms:
            logger.info(f"Room already monitored: {room_key}")
            return room_key

        # Configure Douyin extractor with cookie if provided
        if platform == "douyin" and douyin_cookie and isinstance(extractor, DouyinExtractor):
            extractor.cookie = douyin_cookie

        self._monitored_rooms[room_key] = {
            "room_id": room_id,
            "platform": platform,
            "url": url_or_id,
            "poll_interval": poll_interval,
            "started_at": time.time(),
            "last_poll": 0,
            "stats": {"polls": 0, "events": 0, "errors": 0},
        }

        # Start background monitoring task
        task = asyncio.create_task(
            self._monitor_loop(room_key, extractor, poll_interval),
            name=f"monitor-{room_key}",
        )
        self._tasks[room_key] = task

        logger.info(f"Started monitoring: {room_key}")
        return room_key

    async def stop_monitoring(self, room_key: str) -> None:
        """Stop monitoring a specific room."""
        if room_key in self._tasks:
            self._tasks[room_key].cancel()
            del self._tasks[room_key]
        if room_key in self._monitored_rooms:
            del self._monitored_rooms[room_key]
        logger.info(f"Stopped monitoring: {room_key}")

    def get_monitored_rooms(self) -> list[dict]:
        """Get list of currently monitored rooms with status and latest data."""
        result = []
        for key, cfg in self._monitored_rooms.items():
            result.append({
                "room_key": key,
                "room_id": cfg["room_id"],
                "platform": cfg["platform"],
                "platform_name": PLATFORM_CONFIG.get(cfg["platform"], {}).get("name", cfg["platform"]),
                "url": cfg["url"],
                "started_at": cfg["started_at"],
                "last_poll": cfg["last_poll"],
                "polls": cfg["stats"]["polls"],
                "events": cfg["stats"]["events"],
                "errors": cfg["stats"]["errors"],
                "status": "active" if key in self._tasks else "stopped",
                # 最新房间数据（仪表盘用）
                "room_name": cfg.get("room_name", ""),
                "host_name": cfg.get("host_name", ""),
                "category": cfg.get("category", ""),
                "viewers": cfg.get("viewers", 0),
            })
        return result

    def _update_dashboard_cache(self, room_key: str, room_info) -> None:
        """同步房间数据到后端仪表盘缓存"""
        try:
            from backend.api.v1.dashboard import _cache_room_info
            _cache_room_info(room_key, {
                "room_key": room_key,
                "room_id": room_info.room_id,
                "platform": room_info.platform,
                "room_name": room_info.room_name,
                "host_name": room_info.host_name,
                "category": room_info.category,
                "viewers": room_info.viewer_count,
                "status": room_info.status,
                "_updated": time.time(),
            })
        except Exception:
            pass  # 没有后端时忽略

    async def fetch_room_info_now(self, platform: str,
                                   room_id: str) -> Optional[LiveRoomInfo]:
        """One-time fetch of room info for a platform/room_id pair."""
        extractor = self._extractors.get(platform)
        if not extractor:
            return None
        return await extractor.fetch_room_info(room_id, self._session)

    async def _monitor_loop(self, room_key: str, extractor: PlatformExtractor,
                             poll_interval: float) -> None:
        """Background polling loop for a monitored room."""
        cfg = self._monitored_rooms[room_key]
        room_id = cfg["room_id"]

        logger.info(f"Monitor loop started for {room_key} (interval={poll_interval}s)")

        while self._running:
            try:
                # Fetch room info
                room_info = await extractor.fetch_room_info(room_id, self._session)

                if room_info:
                    cfg["stats"]["polls"] += 1
                    cfg["last_poll"] = time.time()

                    # 更新房间信息到配置中（供仪表盘读取）
                    cfg["room_name"] = room_info.room_name
                    cfg["host_name"] = room_info.host_name
                    cfg["category"] = room_info.category
                    cfg["viewers"] = room_info.viewer_count
                    cfg["status"] = room_info.status

                    # 同步更新仪表盘缓存
                    self._update_dashboard_cache(room_key, room_info)

                    # Emit room_info event
                    event = self._room_info_to_event(room_info)
                    for cb in self._event_callbacks:
                        try:
                            cb(event)
                        except Exception as e:
                            logger.error(f"Event callback error: {e}")
                    cfg["stats"]["events"] += 1

                    # Room is offline -> slow down polling
                    if room_info.status != "live":
                        await asyncio.sleep(poll_interval * 6)
                        continue

                # Fetch comments
                try:
                    comments = await extractor.fetch_comments(room_id, self._session)
                    for comment in comments:
                        event = self._comment_to_event(comment, room_id, extractor.platform)
                        for cb in self._event_callbacks:
                            try:
                                cb(event)
                            except Exception:
                                pass
                        cfg["stats"]["events"] += 1
                except Exception as e:
                    logger.debug(f"Comment fetch error for {room_key}: {e}")

                # Fetch products
                try:
                    products = await extractor.fetch_products(room_id, self._session)
                    for product in products:
                        event = self._product_to_event(product, room_id, extractor.platform)
                        for cb in self._event_callbacks:
                            try:
                                cb(event)
                            except Exception:
                                pass
                        cfg["stats"]["events"] += 1
                except Exception:
                    pass

            except asyncio.CancelledError:
                break
            except Exception as e:
                cfg["stats"]["errors"] += 1
                logger.error(f"Monitor error for {room_key}: {e}")

            await asyncio.sleep(poll_interval)

        logger.info(f"Monitor loop ended for {room_key}")

    def _room_info_to_event(self, info: LiveRoomInfo) -> dict:
        """Convert LiveRoomInfo to standard EventEnvelope dict."""
        return {
            "event_id": str(uuid.uuid4()),
            "event_type": "room_info",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "room_id": info.room_id,
            "user_id": info.host_id,
            "payload": {
                "room_name": info.room_name,
                "host_name": info.host_name,
                "host_id": info.host_id,
                "platform": info.platform,
                "category": info.category,
                "viewer_count": info.viewer_count,
                "like_count": info.like_count,
                "status": info.status,
                "tags": info.tags,
                "thumbnail": info.thumbnail,
            },
            "source": f"crawler_{info.platform}",
            "version": "2.0",
        }

    def _comment_to_event(self, comment: LiveComment, room_id: str,
                           platform: str) -> dict:
        """Convert LiveComment to standard EventEnvelope dict."""
        return {
            "event_id": str(uuid.uuid4()),
            "event_type": "comment",
            "timestamp": comment.timestamp or datetime.now(timezone.utc).isoformat(),
            "room_id": room_id,
            "user_id": comment.user_id,
            "payload": {
                "comment_id": comment.comment_id,
                "text": comment.text,
                "user_name": comment.user_name,
                "user_avatar": comment.user_avatar,
                "user_level": comment.user_level,
            },
            "source": f"crawler_{platform}",
            "version": "2.0",
        }

    def _product_to_event(self, product: LiveProduct, room_id: str,
                           platform: str) -> dict:
        """Convert LiveProduct to standard EventEnvelope dict."""
        return {
            "event_id": str(uuid.uuid4()),
            "event_type": "product_show",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "room_id": room_id,
            "user_id": "",
            "payload": {
                "product_id": product.product_id,
                "product_name": product.product_name,
                "price": product.price,
                "original_price": product.original_price,
                "sales_count": product.sales_count,
                "image_url": product.image_url,
                "category": product.category,
            },
            "source": f"crawler_{platform}",
            "version": "2.0",
        }
