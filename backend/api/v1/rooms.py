"""Live room monitoring API endpoints."""

import json
import time
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.api.v1.dashboard import _cache_room_info

from backend.middleware.auth import require_auth
from backend.models.user import User
from backend.schemas.dashboard import RoomRealtime, PlatformOverview

logger = logging.getLogger("backend.api.rooms")
router = APIRouter(prefix="/rooms", tags=["rooms"])


# Import crawler lazily to avoid startup dependency
_crawler_manager = None


async def get_crawler():
    """Get or create the live crawler manager singleton."""
    global _crawler_manager
    if _crawler_manager is None:
        from crawl_framework.live_platform_crawler import LiveCrawlerManager
        _crawler_manager = LiveCrawlerManager()
        await _crawler_manager.start()
    return _crawler_manager


# Mock room data for demo (used when no real crawler data)
MOCK_ROOMS = [
    {
        "room_id": "30549634", "room_name": "B站官方直播间",
        "platform": "bilibili", "host_name": "B站直播",
        "category": "general", "viewers": 15234, "status": "live",
        "url": "https://live.bilibili.com/30549634",
    },
    {
        "room_id": "1234567890123456", "room_name": "时尚穿搭直播间",
        "platform": "douyin", "host_name": "时尚达人小美",
        "category": "fashion", "viewers": 8900, "status": "live",
        "url": "https://live.douyin.com/1234567890123456",
    },
]


@router.post("/monitor")
async def start_room_monitoring(
    url: str = Query(..., description="直播间URL或ID"),
    platform: Optional[str] = Query(default=None, description="平台: bilibili, douyin, kuaishou, taobao"),
    cookie: Optional[str] = Query(default=None, description="抖音Cookie (可选，用于抖音API认证)"),
    user: User = Depends(require_auth),
):
    """开始监控一个直播间。

    输入直播间URL或ID，系统会自动识别平台并开始实时数据采集。
    采集的数据会进入Kafka流处理管道。

    支持的平台:
    - bilibili (B站直播): 不需要Cookie, 可直接监控
    - douyin (抖音直播): 公开数据有限, 建议提供Cookie
    - kuaishou (快手直播): 需要登录
    - taobao (淘宝直播): 需要登录
    """
    try:
        crawler = await get_crawler()

        # Also add to direct_fetcher
        try:
            from backend.services.direct_fetcher import add_room
            plat = platform or crawler.detect_platform(url)
            extractor = crawler._extractors.get(plat) if plat else None
            rid = url
            if extractor:
                rid = await extractor.extract_room_id(url) or url
            add_room(plat or "douyin", rid)
        except Exception:
            pass

        room_key = await crawler.start_monitoring(
            url_or_id=url,
            platform=platform,
            poll_interval=10.0,
            douyin_cookie=cookie or "",
        )

        # Parse room_key back
        parts = room_key.split(":", 1)
        platform_name = parts[0]
        room_id = parts[1]

        # Try to fetch initial room info
        room_info = await crawler.fetch_room_info_now(platform_name, room_id)

        return {
            "success": True,
            "message": f"开始监控直播间: {room_key}",
            "room_key": room_key,
            "platform": platform_name,
            "room_id": room_id,
            "room_info": {
                "room_name": room_info.room_name if room_info else "",
                "host_name": room_info.host_name if room_info else "",
                "viewer_count": room_info.viewer_count if room_info else 0,
                "status": room_info.status if room_info else "unknown",
            } if room_info else None,
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to start monitoring: {e}")
        raise HTTPException(status_code=500, detail=f"启动监控失败: {str(e)}")


@router.delete("/monitor/{room_key:path}")
async def stop_room_monitoring(
    room_key: str,
    user: User = Depends(require_auth),
):
    """停止监控指定直播间。

    Args:
        room_key: 房间标识 (格式: platform:room_id, 例如 bilibili:30549634)
    """
    try:
        # Also remove from direct_fetcher
        try:
            from backend.services.direct_fetcher import remove_room
            parts = room_key.split(":", 1)
            if len(parts) == 2:
                remove_room(parts[0], parts[1])
        except Exception:
            pass
        crawler = await get_crawler()
        await crawler.stop_monitoring(room_key)
        return {"success": True, "message": f"已停止监控: {room_key}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monitored")
async def list_monitored_rooms(
    user: User = Depends(require_auth),
):
    """获取当前正在监控的直播间列表。"""
    try:
        crawler = await get_crawler()
        rooms = crawler.get_monitored_rooms()

        if not rooms:
            return {
                "rooms": [],
                "total": 0,
                "message": "当前没有监控中的直播间。请使用 POST /api/v1/rooms/monitor 添加。",
                "demo_rooms": MOCK_ROOMS,
            }

        return {
            "rooms": rooms,
            "total": len(rooms),
        }
    except Exception as e:
        logger.error(f"Failed to list monitored rooms: {e}")
        return {
            "rooms": [],
            "total": 0,
            "error": str(e),
            "demo_rooms": MOCK_ROOMS,
        }


@router.get("/info")
async def get_room_info(
    url: Optional[str] = Query(default=None, description="直播间URL"),
    platform: Optional[str] = Query(default=None, description="平台"),
    room_id: Optional[str] = Query(default=None, description="直播间ID"),
):
    """获取直播间信息 (一次性查询，不开始持续监控)。"""
    if not url and not (platform and room_id):
        raise HTTPException(status_code=400, detail="请提供url或platform+room_id")

    try:
        crawler = await get_crawler()

        if url:
            detected_platform = crawler.detect_platform(url)
            if not detected_platform:
                raise HTTPException(status_code=400, detail=f"无法识别平台: {url}")
            extractor = crawler._extractors.get(detected_platform)
            if not extractor:
                raise HTTPException(status_code=400, detail=f"不支持的平台: {detected_platform}")
            rid = await extractor.extract_room_id(url)
            plat = detected_platform
        else:
            plat = platform
            rid = room_id

        # 抖音直接用 direct_fetcher 获取详细数据
        if plat == "douyin":
            try:
                from backend.services.direct_fetcher import get_douyin_room, DOUYIN_COOKIE_FILE
                cookie = ""
                try:
                    with open(DOUYIN_COOKIE_FILE) as f:
                        cookie = f.read().strip()
                except:
                    pass
                data = get_douyin_room(rid, cookie) if cookie else None
                if data:
                    return {
                        "found": True,
                        "platform": "douyin",
                        "room_id": data["room_id"],
                        "room_name": data["title"],
                        "viewer_count": data["viewers"],
                        "viewers_str": data.get("viewers_str", ""),
                        "total_users_str": data.get("total_users_str", ""),
                        "like_count": data.get("like_count", 0),
                        "cart_items": data.get("cart_items", 0),
                        "has_commerce": data.get("has_commerce", False),
                        "status": data.get("status", "live"),
                    }
            except Exception:
                pass

        info = await crawler.fetch_room_info_now(plat, rid)

        if not info:
            return {
                "found": False,
                "message": "无法获取直播间信息，可能是直播间不存在或已下播",
            }

        room_key = f"{plat}:{rid}"
        _cache_room_info(room_key, {
            "room_key": room_key,
            "room_id": info.room_id, "platform": info.platform,
            "room_name": info.room_name, "host_name": info.host_name,
            "category": info.category, "viewers": info.viewer_count,
            "status": info.status, "tags": info.tags,
            "_updated": time.time(),
        })

        return {
            "found": True,
            "platform": info.platform, "room_id": info.room_id,
            "room_name": info.room_name, "host_name": info.host_name,
            "category": info.category, "viewer_count": info.viewer_count,
            "status": info.status, "tags": info.tags,
            "raw_url": info.raw_url, "thumbnail": info.thumbnail,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get room info: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/platforms")
async def list_platforms():
    """获取支持的直播平台列表。"""
    return {
        "platforms": [
            {
                "id": "bilibili",
                "name": "B站直播",
                "base_url": "https://live.bilibili.com",
                "requires_auth": False,
                "description": "无需登录即可监控基础数据 (房间信息、弹幕评论)",
                "example": "https://live.bilibili.com/30549634",
            },
            {
                "id": "douyin",
                "name": "抖音直播",
                "base_url": "https://live.douyin.com",
                "requires_auth": False,
                "description": "基础房间信息可获取，完整功能建议提供Cookie",
                "example": "https://live.douyin.com/123456789",
            },
            {
                "id": "kuaishou",
                "name": "快手直播",
                "base_url": "https://live.kuaishou.com",
                "requires_auth": True,
                "description": "需要登录认证",
                "example": "https://live.kuaishou.com/u/userId",
            },
            {
                "id": "taobao",
                "name": "淘宝直播",
                "base_url": "https://h5.m.taobao.com/taolive",
                "requires_auth": True,
                "description": "需要淘宝登录认证",
                "example": "淘宝直播分享链接",
            },
        ]
    }
