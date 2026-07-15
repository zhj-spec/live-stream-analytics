"""WebSocket real-time data endpoints.

Provides two WS endpoints:
- /ws/realtime/platform    — Platform-wide real-time feed
- /ws/realtime/rooms/{id}  — Single-room real-time feed

Protocol:
  Server pushes: {"type": "metric_update", "channel": "...", "timestamp": "...", "data": {...}}
  Client sends:  {"action": "subscribe|unsubscribe", "channel": "..."}

Authentication is via JWT token in query parameter: ?token=xxx
"""

import asyncio
import json
import logging
import time
from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query

from backend.api.ws.connection_manager import ConnectionManager
from backend.dependencies import get_dashboard_service
from backend.services.dashboard_service import DashboardService
from backend.core.security import decode_token
from backend.config import get_settings

logger = logging.getLogger("backend.ws.realtime")
router = APIRouter()

# Global connection manager (initialized on app startup)
manager: ConnectionManager | None = None


def get_manager() -> ConnectionManager:
    global manager
    if manager is None:
        settings = get_settings()
        manager = ConnectionManager(
            heartbeat_interval=settings.app.ws_heartbeat_interval,
            max_connections=settings.app.ws_max_connections,
        )
    return manager


async def _get_degraded_overview() -> dict:
    """降级模式：直接从爬虫获取实时数据"""
    import datetime
    try:
        from backend.api.v1.rooms import get_crawler
        crawler = await get_crawler()
        monitored = crawler.get_monitored_rooms()
    except Exception:
        monitored = []

    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if monitored:
        top_rooms = []
        total_viewers = 0
        for r in monitored[:5]:
            v = r.get("viewers", 0) or 0
            total_viewers += v
            top_rooms.append({
                "room_id": r.get("room_key", ""),
                "room_name": r.get("room_name", ""),
                "host_name": r.get("host_name", ""),
                "category": r.get("category", "general"),
                "viewers": v,
                "gmv": 0,
                "status": r.get("status", "live"),
            })
        return {
            "active_rooms": len(monitored),
            "total_viewers": total_viewers,
            "today_gmv": 0, "today_orders": 0,
            "avg_conversion": 0, "platform_sentiment": 0,
            "top_rooms": top_rooms, "recent_alerts": [],
            "timestamp": now,
            "note": "实时监控中",
        }
    return {
        "active_rooms": 0, "total_viewers": 0,
        "today_gmv": 0, "today_orders": 0,
        "avg_conversion": 0, "platform_sentiment": 0,
        "top_rooms": [], "recent_alerts": [],
        "timestamp": now,
        "note": "输入直播间链接，点「开始监控」",
    }


async def _authenticate_ws(websocket: WebSocket) -> str:
    """Validate JWT token from query params. Returns user_id or empty string."""
    token = websocket.query_params.get("token", "")
    if not token:
        return "anonymous"

    payload = decode_token(token)
    if not payload:
        return "anonymous"

    return payload.get("sub", "anonymous")


@router.websocket("/ws/realtime/platform")
async def platform_feed(websocket: WebSocket):
    """WebSocket endpoint for platform-wide real-time data feed.

    Pushes platform overview every 2 seconds:
    {type: "metric_update", channel: "platform", data: {active_rooms, total_viewers, ...}}
    """
    mgr = get_manager()
    user_id = await _authenticate_ws(websocket)

    await mgr.connect(websocket, user_id)
    await mgr.subscribe(websocket, "platform")

    settings = get_settings()
    push_interval = settings.app.ws_push_interval
    dashboard_service: DashboardService | None = None

    try:
        dashboard_service = await get_dashboard_service()
    except Exception as e:
        logger.warning(f"Dashboard service unavailable for WS: {e}")

    try:
        while True:
            try:
                # Listen for client messages (with timeout for push loop)
                client_msg = await asyncio.wait_for(
                    websocket.receive_text(), timeout=push_interval
                )
                msg_data = json.loads(client_msg)

                action = msg_data.get("action", "")
                channel = msg_data.get("channel", "")

                if action == "subscribe" and channel:
                    await mgr.subscribe(websocket, channel)
                elif action == "unsubscribe" and channel:
                    await mgr.unsubscribe(websocket, channel)

            except asyncio.TimeoutError:
                # Push platform data (real or degraded)
                try:
                    if dashboard_service:
                        overview = await dashboard_service.get_platform_overview()
                    else:
                        # Degraded mode: read directly from crawler
                        overview = await _get_degraded_overview()
                except Exception:
                    overview = {"active_rooms": 0, "total_viewers": 0, "note": "采集数据中..."}

                await mgr.broadcast("platform", {
                    "type": "metric_update",
                    "channel": "platform",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "data": overview,
                })

    except WebSocketDisconnect:
        logger.info(f"WS platform feed disconnected: user={user_id}")
    except Exception as e:
        logger.error(f"WS platform feed error: {e}")
    finally:
        await mgr.disconnect(websocket)


@router.websocket("/ws/realtime/rooms/{room_id}")
async def room_feed(websocket: WebSocket, room_id: str):
    """WebSocket endpoint for single-room real-time data feed.

    Pushes room-specific metrics every 2 seconds:
    {type: "metric_update", channel: "room:{room_id}", data: {viewers, gmv, sentiment, ...}}
    """
    mgr = get_manager()
    user_id = await _authenticate_ws(websocket)

    await mgr.connect(websocket, user_id)
    channel = f"room:{room_id}"
    await mgr.subscribe(websocket, channel)

    settings = get_settings()
    push_interval = settings.app.ws_push_interval
    dashboard_service: DashboardService | None = None

    try:
        dashboard_service = await get_dashboard_service()
    except Exception as e:
        logger.warning(f"Dashboard service unavailable for WS: {e}")

    try:
        while True:
            try:
                client_msg = await asyncio.wait_for(
                    websocket.receive_text(), timeout=push_interval
                )
                msg_data = json.loads(client_msg)
                action = msg_data.get("action", "")

                if action == "subscribe":
                    await mgr.subscribe(websocket, f"room:{room_id}")
                elif action == "unsubscribe":
                    await mgr.unsubscribe(websocket, f"room:{room_id}")

            except asyncio.TimeoutError:
                if dashboard_service:
                    room_data = await dashboard_service.get_room_realtime(room_id)
                    if room_data:
                        await mgr.broadcast(channel, {
                            "type": "metric_update",
                            "channel": channel,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "data": room_data,
                        })
                else:
                    await mgr.broadcast(channel, {
                        "type": "heartbeat",
                        "channel": channel,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    })

    except WebSocketDisconnect:
        logger.info(f"WS room feed disconnected: room={room_id}, user={user_id}")
    except Exception as e:
        logger.error(f"WS room feed error: {e}")
    finally:
        await mgr.disconnect(websocket)
