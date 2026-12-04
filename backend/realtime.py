"""GARAGEOS Real-Time WebSocket Event Manager and Broadcaster."""

from __future__ import annotations

import asyncio
from datetime import datetime
import json
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import WebSocket, WebSocketDisconnect

IST = ZoneInfo("Asia/Kolkata")


class RealtimeManager:
    """Manages active WebSocket connections and broadcasts typed workshop events."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []
        self._loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register an incoming WebSocket connection."""
        await websocket.accept()
        self.active_connections.append(websocket)
        # Store loop reference for thread-safe cross-thread broadcasting
        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            pass

    def disconnect(self, websocket: WebSocket) -> None:
        """Unregister a disconnected WebSocket connection."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, event_type: str, data: dict[str, Any], role: str | None = None) -> None:
        """Broadcast a message asynchronously to all active WebSocket clients."""
        payload = {
            "type": event_type,
            "data": data,
            "role": role,
            "timestamp": datetime.now(IST).isoformat(),
        }
        text_payload = json.dumps(payload, default=str)
        dead_connections: list[WebSocket] = []

        for connection in list(self.active_connections):
            try:
                await connection.send_text(text_payload)
            except Exception:
                dead_connections.append(connection)

        for dead in dead_connections:
            self.disconnect(dead)

    def broadcast_sync(self, event_type: str, data: dict[str, Any], role: str | None = None) -> None:
        """Thread-safe synchronous broadcast helper for background workers or sync endpoints."""
        if not self.active_connections:
            return

        payload = {
            "type": event_type,
            "data": data,
            "role": role,
            "timestamp": datetime.now(IST).isoformat(),
        }
        text_payload = json.dumps(payload, default=str)

        try:
            loop = self._loop or asyncio.get_event_loop()
            if loop.is_running():
                asyncio.run_coroutine_threadsafe(self._send_to_all(text_payload), loop)
            else:
                loop.run_until_complete(self._send_to_all(text_payload))
        except Exception:
            # Fallback for environments without active loop
            pass

    async def _send_to_all(self, text_payload: str) -> None:
        dead_connections: list[WebSocket] = []
        for connection in list(self.active_connections):
            try:
                await connection.send_text(text_payload)
            except Exception:
                dead_connections.append(connection)
        for dead in dead_connections:
            self.disconnect(dead)


# Global singleton instance
realtime_manager = RealtimeManager()


async def broadcast_event(event_type: str, data: dict[str, Any], role: str | None = None) -> None:
    """Convenience helper to broadcast an event asynchronously."""
    await realtime_manager.broadcast(event_type, data, role)


def broadcast_event_sync(event_type: str, data: dict[str, Any], role: str | None = None) -> None:
    """Convenience helper to broadcast an event synchronously."""
    realtime_manager.broadcast_sync(event_type, data, role)
