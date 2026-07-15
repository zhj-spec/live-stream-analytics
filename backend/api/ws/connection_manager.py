"""WebSocket connection manager for real-time data push.

Manages active WS connections per channel (platform-wide, per-room).
Handles connection registration, heartbeat, and graceful cleanup.
"""

import asyncio
import json
import logging
import time
from typing import Optional

from fastapi import WebSocket
from starlette.websockets import WebSocketState

logger = logging.getLogger("backend.ws")


class ConnectionManager:
    """Manages WebSocket connections grouped by subscription channels.

    Supports:
    - Channel-based subscriptions (platform, room:{id})
    - Heartbeat/ping-pong keepalive
    - Broadcast to channel subscribers
    - Connection limits and cleanup
    """

    def __init__(self, heartbeat_interval: int = 30, max_connections: int = 1000):
        self.heartbeat_interval = heartbeat_interval
        self.max_connections = max_connections

        # channel -> set of WebSocket connections
        self._channels: dict[str, set[WebSocket]] = {}
        # WebSocket -> metadata
        self._connections: dict[WebSocket, dict] = {}
        # Lock for thread-safe operations
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, user_id: str = "") -> None:
        """Accept a new WebSocket connection.

        Args:
            websocket: The WebSocket connection to accept.
            user_id: Authenticated user ID (for per-user subscriptions).
        """
        await websocket.accept()

        async with self._lock:
            if len(self._connections) >= self.max_connections:
                await websocket.close(code=1013, reason="Too many connections")
                return

            self._connections[websocket] = {
                "user_id": user_id,
                "subscriptions": set(),
                "connected_at": time.time(),
            }

        # Send welcome message
        await self._send(websocket, {
            "type": "connected",
            "timestamp": time.time(),
            "data": {"message": "Connected to live-stream analytics"},
        })

        logger.info(f"WS connected: user={user_id}, total={len(self._connections)}")

    async def disconnect(self, websocket: WebSocket) -> None:
        """Clean up a disconnected WebSocket."""
        async with self._lock:
            if websocket not in self._connections:
                return

            meta = self._connections.pop(websocket)

            # Remove from all subscribed channels
            for channel in meta.get("subscriptions", set()):
                if channel in self._channels:
                    self._channels[channel].discard(websocket)
                    if not self._channels[channel]:
                        del self._channels[channel]

        try:
            if websocket.client_state != WebSocketState.DISCONNECTED:
                await websocket.close()
        except Exception:
            pass

        logger.info(f"WS disconnected: user={meta.get('user_id')}, total={len(self._connections)}")

    async def subscribe(self, websocket: WebSocket, channel: str) -> None:
        """Subscribe a connection to a channel.

        Channels:
        - "platform" - platform-wide real-time feed
        - "room:{room_id}" - single room real-time feed
        """
        async with self._lock:
            if websocket not in self._connections:
                return

            if channel not in self._channels:
                self._channels[channel] = set()

            self._channels[channel].add(websocket)
            self._connections[websocket]["subscriptions"].add(channel)

            logger.debug(f"WS subscribed: channel={channel}")

    async def unsubscribe(self, websocket: WebSocket, channel: str) -> None:
        """Unsubscribe from a channel."""
        async with self._lock:
            if channel in self._channels:
                self._channels[channel].discard(websocket)
                if not self._channels[channel]:
                    del self._channels[channel]

            if websocket in self._connections:
                self._connections[websocket]["subscriptions"].discard(channel)

    async def broadcast(self, channel: str, message: dict) -> None:
        """Broadcast a message to all subscribers of a channel.

        Args:
            channel: Channel name ("platform", "room:{id}").
            message: Message dict (will be JSON-serialized).
        """
        async with self._lock:
            subscribers = list(self._channels.get(channel, set()))

        if not subscribers:
            return

        payload = json.dumps(message, ensure_ascii=False)

        # Send to all subscribers concurrently
        tasks = []
        for ws in subscribers:
            if ws.client_state == WebSocketState.CONNECTED:
                tasks.append(self._safe_send(ws, payload))

        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            # Log any errors
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.warning(f"WS send error: {result}")

    async def send_to_user(self, user_id: str, message: dict) -> None:
        """Send a message to all connections for a specific user."""
        payload = json.dumps(message, ensure_ascii=False)
        async with self._lock:
            user_connections = [
                ws for ws, meta in self._connections.items()
                if meta["user_id"] == user_id
            ]
        for ws in user_connections:
            if ws.client_state == WebSocketState.CONNECTED:
                await self._safe_send(ws, payload)

    async def _send(self, websocket: WebSocket, message: dict) -> None:
        """Send a dict as JSON to a WebSocket."""
        await websocket.send_json(message)

    async def _safe_send(self, websocket: WebSocket, text: str) -> None:
        """Send text safely, catching disconnects."""
        try:
            await websocket.send_text(text)
        except Exception:
            await self.disconnect(websocket)

    async def cleanup_stale(self, max_idle_seconds: int = 120) -> int:
        """Remove connections that haven't responded to pings."""
        now = time.time()
        to_remove = []
        async with self._lock:
            for ws, meta in self._connections.items():
                last_seen = meta.get("last_seen", meta["connected_at"])
                if now - last_seen > max_idle_seconds:
                    to_remove.append(ws)

        for ws in to_remove:
            await self.disconnect(ws)

        return len(to_remove)

    @property
    def connection_count(self) -> int:
        return len(self._connections)

    @property
    def channel_count(self) -> int:
        return len(self._channels)
