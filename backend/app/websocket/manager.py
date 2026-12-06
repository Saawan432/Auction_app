from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any, Dict, Set

from fastapi import WebSocket

logger = logging.getLogger("auction.ws")


class AuctionWebSocketManager:
    """Manages WebSocket connections grouped by auction_id."""

    def __init__(self) -> None:
        self._rooms: Dict[str, Set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, auction_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._rooms[auction_id].add(websocket)
        logger.debug("WS connected to auction %s (total=%d)", auction_id, len(self._rooms[auction_id]))

    async def disconnect(self, auction_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            room = self._rooms.get(auction_id)
            if room and websocket in room:
                room.discard(websocket)
                if not room:
                    del self._rooms[auction_id]

    async def broadcast_to_auction(self, auction_id: str, payload: Dict[str, Any]) -> None:
        async with self._lock:
            sockets = list(self._rooms.get(auction_id, set()))

        if not sockets:
            return

        stale: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)

        if stale:
            async with self._lock:
                room = self._rooms.get(auction_id)
                if room:
                    for ws in stale:
                        room.discard(ws)
                    if not room:
                        del self._rooms[auction_id]


ws_manager = AuctionWebSocketManager()
