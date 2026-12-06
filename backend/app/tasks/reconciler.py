from __future__ import annotations

import asyncio
import logging

from app.core.database import SessionLocal
from app.services.bidding_engine import BiddingEngine
from app.websocket.manager import ws_manager

logger = logging.getLogger("auction.reconciler")


async def run_auction_reconciler(interval_seconds: int = 15) -> None:
    """Periodically reconciles scheduled and expired auctions and notifies connected WebSocket clients."""
    while True:
        try:
            db = SessionLocal()
            try:
                events = BiddingEngine.reconcile_auctions(db)
            finally:
                db.close()

            for evt in events:
                await ws_manager.broadcast_to_auction(evt["auction_id"], evt)
                if evt.get("winner_id"):
                    await ws_manager.broadcast_to_user(
                        evt["winner_id"],
                        {"type": "notification_created", "auction_id": evt["auction_id"]},
                    )
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Reconciler error: %s", exc)
        await asyncio.sleep(interval_seconds)
