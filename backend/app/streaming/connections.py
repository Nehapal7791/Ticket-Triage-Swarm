"""WebSocket connection registry + broadcast (real-time delivery to clients).

Tracks each connected viewer (by id) and each ops dashboard, so a resolution can
be pushed to one viewer or fanned out to every viewer affected by an incident.
Sends are best-effort: a dead socket is dropped, never crashes a broadcast.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self._viewers: dict[str, WebSocket] = {}
        self._ops: set[WebSocket] = set()

    async def connect_viewer(self, viewer_id: str, ws: WebSocket) -> None:
        await ws.accept()
        self._viewers[viewer_id] = ws

    def disconnect_viewer(self, viewer_id: str) -> None:
        self._viewers.pop(viewer_id, None)

    async def connect_ops(self, ws: WebSocket) -> None:
        await ws.accept()
        self._ops.add(ws)

    def disconnect_ops(self, ws: WebSocket) -> None:
        self._ops.discard(ws)

    async def send_viewer(self, viewer_id: str, data: dict) -> None:
        ws = self._viewers.get(viewer_id)
        if ws is not None:
            await self._safe_send(ws, data)

    async def broadcast_viewers(self, viewer_ids: Iterable[str], data: dict) -> None:
        for viewer_id in list(viewer_ids):
            await self.send_viewer(viewer_id, data)

    async def broadcast_ops(self, data: dict) -> None:
        for ws in list(self._ops):
            await self._safe_send(ws, data, on_fail=lambda: self._ops.discard(ws))

    def viewer_count(self) -> int:
        return len(self._viewers)

    def ops_count(self) -> int:
        return len(self._ops)

    @staticmethod
    async def _safe_send(ws: WebSocket, data: dict,
                         on_fail: Callable[[], None] | None = None) -> None:
        try:
            await ws.send_json(data)
        except Exception:  # socket closed mid-broadcast -> drop it, keep going
            if on_fail is not None:
                on_fail()
