"""WebSocket routes for real-time workshop state and event broadcasting."""

from __future__ import annotations

import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.realtime import realtime_manager

router = APIRouter(tags=["realtime"])


@router.websocket("/ws/events")
@router.websocket("/api/v1/ws/events")
async def websocket_events_endpoint(websocket: WebSocket) -> None:
    """Live bidirectional WebSocket endpoint streaming workshop state events."""
    await realtime_manager.connect(websocket)
    try:
        # Send initial connection acknowledgment
        await websocket.send_json({
            "type": "connection.established",
            "data": {"status": "connected", "channel": "garageos.events"},
        })
        while True:
            # Keep connection open; receive ping or client-side telemetry
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        realtime_manager.disconnect(websocket)
    except Exception:
        realtime_manager.disconnect(websocket)
