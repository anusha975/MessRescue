from typing import Any, Dict, Set
from fastapi import WebSocket


class BatchRealtimeHub:
    """Manages WebSocket subscriptions per batch_id for live pool updates."""

    def __init__(self) -> None:
        self._channels: Dict[str, Set[WebSocket]] = {}

    async def connect(self, batch_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._channels.setdefault(batch_id, set()).add(websocket)

    def disconnect(self, batch_id: str, websocket: WebSocket) -> None:
        conns = self._channels.get(batch_id)
        if not conns:
            return
        conns.discard(websocket)
        if not conns:
            self._channels.pop(batch_id, None)

    async def broadcast(self, batch_id: str, payload: Dict[str, Any]) -> None:
        conns = list(self._channels.get(batch_id, set()))
        stale: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect(batch_id, ws)


batch_realtime_hub = BatchRealtimeHub()
