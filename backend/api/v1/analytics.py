"""Historical analytics API endpoints.

Queries Hive ADS tables for historical data: viewer trends, sales,
sentiment analysis, product rankings, room performance, conversion funnels.
"""

import logging
from fastapi import APIRouter, Depends, Query
from typing import Optional

from backend.dependencies import get_hive
from backend.services.hive_client import HiveClient
from backend.middleware.auth import require_auth
from backend.models.user import User

logger = logging.getLogger("backend.api.analytics")
router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/viewers")
async def get_viewer_analytics(
    room_id: Optional[str] = Query(default=None),
    start: Optional[str] = Query(default=None, description="ISO 8601 start"),
    end: Optional[str] = Query(default=None, description="ISO 8601 end"),
    granularity: str = Query(default="hour", pattern="^(minute|hour|day)$"),
    hive: HiveClient = Depends(get_hive),
    _user: User = Depends(require_auth),
):
    """Query historical viewer metrics."""
    if room_id:
        data = await hive.get_viewer_history(room_id, start or "", end or "", granularity)
    else:
        data = await hive.query("""
            SELECT dt, hour_slot, SUM(avg_viewers) as total_viewers,
                   SUM(total_enters) as total_enters
            FROM live_dws.dws_platform_hourly
            ORDER BY hour_slot DESC
            LIMIT 168
        """)

    return {
        "series": data,
        "summary": {
            "avg_viewers": sum(d.get("avg_viewers", 0) for d in data) / max(len(data), 1),
            "data_points": len(data),
        },
    }


@router.get("/sales")
async def get_sales_analytics(
    room_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    start: Optional[str] = Query(default=None),
    end: Optional[str] = Query(default=None),
    hive: HiveClient = Depends(get_hive),
    _user: User = Depends(require_auth),
):
    """Query historical sales metrics."""
    if room_id:
        data = await hive.get_sales_history(room_id, start or "", end or "", category or "")
    else:
        data = await hive.query("""
            SELECT dt, SUM(total_gmv) as total_gmv,
                   SUM(total_orders) as total_orders
            FROM live_dws.dws_platform_hourly
            GROUP BY dt
            ORDER BY dt DESC
            LIMIT 30
        """)

    total_gmv = sum(d.get("gmv", 0) for d in data)
    total_orders = sum(d.get("order_count", 0) for d in data)

    return {
        "series": data,
        "summary": {
            "total_gmv": round(total_gmv, 2),
            "total_orders": total_orders,
            "avg_order_value": round(total_gmv / max(total_orders, 1), 2),
        },
    }


@router.get("/sentiment")
async def get_sentiment_analytics(
    room_id: Optional[str] = Query(default=None),
    start: Optional[str] = Query(default=None),
    end: Optional[str] = Query(default=None),
    hive: HiveClient = Depends(get_hive),
    _user: User = Depends(require_auth),
):
    """Query sentiment trend data."""
    data = await hive.get_sentiment_history(
        room_id=room_id or "", start=start or "", end=end or "",
    )
    avg_sentiment = sum(d.get("sentiment_score", 0) for d in data) / max(len(data), 1)

    return {
        "series": data,
        "summary": {
            "avg_sentiment": round(avg_sentiment, 3),
            "total_comments": sum(d.get("total_comments", 0) for d in data),
        },
    }


@router.get("/products")
async def get_product_rankings(
    dt: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    sort_by: str = Query(default="composite_score", pattern="^(gmv|sales_volume|sentiment_score|composite_score)$"),
    hive: HiveClient = Depends(get_hive),
    _user: User = Depends(require_auth),
):
    """Get product performance rankings."""
    products = await hive.get_hot_products(dt or "", limit)
    # Sort by requested field
    if sort_by != "composite_score":
        products.sort(key=lambda p: p.get(sort_by, 0), reverse=True)
    return {
        "products": products,
        "total_count": len(products),
        "query_params": {"dt": dt, "sort_by": sort_by},
    }


@router.get("/rooms")
async def get_room_performance(
    dt: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    hive: HiveClient = Depends(get_hive),
    _user: User = Depends(require_auth),
):
    """Get room performance scorecard."""
    rooms = await hive.get_room_performance(dt or "", limit)
    return {
        "rooms": rooms,
        "total_count": len(rooms),
        "query_params": {"dt": dt},
    }


@router.get("/funnel")
async def get_conversion_funnel(
    dt: Optional[str] = Query(default=None),
    hive: HiveClient = Depends(get_hive),
    _user: User = Depends(require_auth),
):
    """Get conversion funnel data."""
    steps = await hive.get_conversion_funnel(dt or "")
    overall = steps[-1]["overall_conversion"] if steps else 0.0
    return {
        "steps": steps,
        "overall_conversion": overall,
    }
