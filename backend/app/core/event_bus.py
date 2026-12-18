"""WebSocket transaction event bus with connection tracking and replay support."""
from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, Set

from fastapi import WebSocket


@dataclass
class ConnectionMetrics:
    total_connections_opened: int = 0
    total_events_broadcast: int = 0
    total_replays_served: int = 0


class TransactionEventBus:
    def __init__(self) -> None:
        self._rooms: Dict[str, Set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()
        self.metrics = ConnectionMetrics()

    async def connect(self, transaction_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._rooms[transaction_id].add(websocket)
            self.metrics.total_connections_opened += 1

    async def disconnect(self, transaction_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            room = self._rooms.get(transaction_id)
            if room is not None:
                room.discard(websocket)
                if not room:
                    del self._rooms[transaction_id]

    async def broadcast(self, transaction_id: str, event_payload: Dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._rooms.get(transaction_id, ()))
        stale: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(event_payload)
                self.metrics.total_events_broadcast += 1
            except Exception:
                stale.append(ws)
        if stale:
            async with self._lock:
                room = self._rooms.get(transaction_id)
                if room is not None:
                    for ws in stale:
                        room.discard(ws)

    def active_connections(self) -> int:
        return sum(len(room) for room in self._rooms.values())

    def snapshot_metrics(self) -> Dict[str, int]:
        return {
            "active_connections": self.active_connections(),
            "active_transaction_rooms": len(self._rooms),
            "total_connections_opened": self.metrics.total_connections_opened,
            "total_events_broadcast": self.metrics.total_events_broadcast,
            "total_replays_served": self.metrics.total_replays_served,
        }


event_bus = TransactionEventBus()
