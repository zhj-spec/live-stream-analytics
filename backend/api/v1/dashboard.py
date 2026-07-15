"""Dashboard real-time data API endpoints."""

import logging
from typing import Optional, List
from fastapi import APIRouter, Depends, Query

from backend.dependencies import get_dashboard_service, get_hive
from backend.services.dashboard_service import DashboardService
from backend.services.hive_client import HiveClient
from backend.middleware.auth import require_auth
from backend.models.user import User

logger = logging.getLogger("backend.api.dashboard")
router = APIRouter(prefix="/dashboard", tags=["dashboard"])

# 爬虫缓存 - 存储最近一次房间查询/监控的数据
_room_info_cache: dict[str, dict] = {}


def _cache_room_info(room_key: str, info: dict) -> None:
    """缓存爬虫获取的房间信息供仪表盘使用"""
    _room_info_cache[room_key] = info


def _get_cached_monitored_rooms() -> list[dict]:
    """获取缓存的已监控房间数据，过滤掉超过5分钟未更新的"""
    import time
    now = time.time()
    result = []
    for key, info in list(_room_info_cache.items()):
        age = now - info.get("_updated", 0)
        if age < 300:  # 5分钟内有效
            result.append(info)
    return result


@router.get("/overview")
async def get_platform_overview(
    dashboard: DashboardService | None = Depends(get_dashboard_service),
    _user: User = Depends(require_auth),
):
    """Get platform-wide real-time overview snapshot."""
    # Always fetch real data from Douyin API
    try:
        from backend.services.direct_fetcher import get_dashboard_data
        return get_dashboard_data()
    except Exception:
        import datetime
        return {
            "active_rooms": 0, "total_viewers": 0,
            "today_gmv": 0, "today_orders": 0,
            "avg_conversion": 0.0, "platform_sentiment": 0.0,
            "top_rooms": [], "recent_alerts": [],
            "timestamp": datetime.datetime.now().isoformat(),
            "note": "数据采集中...",
        }


@router.get("/rooms/{room_id}/realtime")
async def get_room_realtime(
    room_id: str,
    dashboard: DashboardService | None = Depends(get_dashboard_service),
    _user: User = Depends(require_auth),
):
    """Get comprehensive real-time data for a single room."""
    if dashboard is None:
        return {"room_id": room_id, "status": "degraded", "note": "Redis unavailable"}
    data = await dashboard.get_room_realtime(room_id)
    if not data:
        # Return empty structure with room_id
        return {
            "room_id": room_id,
            "status": "unknown",
            "viewers": 0, "peak_viewers": 0,
            "gmv": 0, "order_count": 0,
            "sentiment_score": 0,
            "hot_products": [],
            "recent_comments": [],
            "recent_alerts": [],
            "timestamp": "",
        }
    return data


@router.get("/hot-products")
async def get_hot_products(
    limit: int = Query(default=20, ge=1, le=100),
    dashboard: DashboardService | None = Depends(get_dashboard_service),
    _user: User = Depends(require_auth),
):
    """Get current hot products ranking."""
    if dashboard is None:
        return []
    return await dashboard.get_hot_products_ranking(limit)


@router.get("/alerts")
async def get_active_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    dashboard: DashboardService | None = Depends(get_dashboard_service),
    _user: User = Depends(require_auth),
):
    """Get active anomaly alerts."""
    if dashboard is None:
        return []
    return await dashboard.get_active_alerts(limit)
