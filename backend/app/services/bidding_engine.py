from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.auction import Auction, AuctionStatus, Bid, Listing, ListingStatus
from app.models.order import Order, OrderStatus
from app.models.user import User
from app.services.notification_service import NotificationService

logger = logging.getLogger("auction.bidding")


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class BiddingEngine:
    @staticmethod
    def compute_next_minimum_bid(auction: Auction) -> Decimal:
        if auction.bid_count == 0:
            return auction.starting_price
        return auction.current_price + auction.min_increment

    @staticmethod
    def place_bid(
        db: Session,
        auction_id: str,
        bidder: User,
        amount: Decimal,
        idempotency_key: Optional[str] = None,
    ) -> Tuple[Bid, Auction, Dict[str, Any]]:
        """
        Server-authoritative bid placement with row locking (Postgres) and optimistic version guard.
        Returns (bid, auction, broadcast_event) AFTER commit so callers only broadcast committed state.
        """
        now = datetime.now(timezone.utc)

        # Idempotency check before locking
        if idempotency_key:
            existing = db.scalar(
                select(Bid).where(
                    Bid.idempotency_key == idempotency_key,
                    Bid.auction_id == auction_id,
                    Bid.bidder_id == bidder.id,
                )
            )
            if existing:
                auction = db.get(Auction, auction_id)
                event = BiddingEngine._build_bid_event(auction, existing, bidder.username, extended=False)
                return existing, auction, event

        # Lock auction row on PostgreSQL; SQLite uses optimistic version check below
        stmt = select(Auction).where(Auction.id == auction_id)
        if db.bind and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update()

        auction = db.scalar(stmt)
        if not auction:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Auction not found")

        listing = db.get(Listing, auction.listing_id)
        if not listing or listing.status != ListingStatus.APPROVED.value:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Auction listing is not active")

        if auction.seller_id == bidder.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sellers cannot bid on their own auctions")

        starts_at = _ensure_utc(auction.starts_at)
        ends_at = _ensure_utc(auction.ends_at)

        # Auto-transition scheduled -> live if start time has arrived
        if auction.status == AuctionStatus.SCHEDULED.value and starts_at <= now < ends_at:
            auction.status = AuctionStatus.LIVE.value

        if auction.status != AuctionStatus.LIVE.value:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Auction is not live (status: {auction.status})")

        if now >= ends_at:
            BiddingEngine._close_single_auction(db, auction, now)
            db.commit()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Auction has already ended")

        min_required = BiddingEngine.compute_next_minimum_bid(auction)
        if amount < min_required:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Bid must be at least ₹{min_required:.2f}",
            )

        previous_winner_id = auction.winner_id

        # Mark previous winning bid as no longer winning
        if auction.winning_bid_id:
            db.execute(update(Bid).where(Bid.id == auction.winning_bid_id).values(is_winning=False))

        new_bid = Bid(
            auction_id=auction.id,
            bidder_id=bidder.id,
            amount=amount,
            idempotency_key=idempotency_key,
            is_winning=True,
        )
        db.add(new_bid)
        db.flush()

        # Anti-sniping extension
        extended = False
        new_ends_at = ends_at
        remaining = (ends_at - now).total_seconds()
        if auction.anti_snipe_window_seconds > 0 and remaining <= auction.anti_snipe_window_seconds:
            new_ends_at = ends_at + timedelta(seconds=auction.anti_snipe_extension_seconds)
            extended = True

        reserve_met = auction.reserve_price is None or amount >= auction.reserve_price

        # Optimistic concurrency guard: ensure version matches what we read
        expected_version = auction.version
        result = db.execute(
            update(Auction)
            .where(Auction.id == auction.id, Auction.version == expected_version)
            .values(
                current_price=amount,
                bid_count=auction.bid_count + 1,
                winner_id=bidder.id,
                winning_bid_id=new_bid.id,
                reserve_met=reserve_met,
                ends_at=new_ends_at,
                status=AuctionStatus.LIVE.value,
                version=expected_version + 1,
                updated_at=now,
            )
        )
        if result.rowcount != 1:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Concurrent bid detected. Please retry with the updated price.",
            )

        # Notify previous highest bidder if outbid
        if previous_winner_id and previous_winner_id != bidder.id:
            NotificationService.notify_outbid(
                db=db,
                previous_bidder_id=previous_winner_id,
                auction_id=auction.id,
                title=listing.title,
                new_amount=f"{amount:.2f}",
            )

        # Lightweight heuristic risk signal check (non-blocking, human-review only)
        BiddingEngine._check_risk_signals(db, auction, new_bid, bidder.id, amount)

        db.commit()
        db.refresh(auction)
        db.refresh(new_bid)

        event = BiddingEngine._build_bid_event(auction, new_bid, bidder.username, extended=extended)
        return new_bid, auction, event

    @staticmethod
    def _build_bid_event(auction: Auction, bid: Bid, bidder_username: str, extended: bool) -> Dict[str, Any]:
        return {
            "type": "bid_accepted",
            "auction_id": auction.id,
            "bid": {
                "id": bid.id,
                "auction_id": bid.auction_id,
                "bidder_id": bid.bidder_id,
                "bidder_username": bidder_username,
                "amount": float(bid.amount),
                "is_winning": bid.is_winning,
                "created_at": bid.created_at.isoformat(),
            },
            "current_price": float(auction.current_price),
            "next_minimum_bid": float(BiddingEngine.compute_next_minimum_bid(auction)),
            "bid_count": auction.bid_count,
            "reserve_met": auction.reserve_met,
            "ends_at": _ensure_utc(auction.ends_at).isoformat(),
            "anti_snipe_extended": extended,
            "server_time": datetime.now(timezone.utc).isoformat(),
        }

    @staticmethod
    def _check_risk_signals(db: Session, auction: Auction, bid: Bid, bidder_id: str, amount: Decimal) -> None:
        from app.models.governance import RiskSignal

        # Example heuristic: unusually large jump (> 5x min_increment above current price)
        if auction.bid_count > 0 and (amount - auction.current_price) > (auction.min_increment * 10):
            signal = RiskSignal(
                auction_id=auction.id,
                user_id=bidder_id,
                bid_id=bid.id,
                risk_score=0.65,
                signal_type="unusual_bid_jump",
                explanation=(
                    f"Bid of ₹{amount:.2f} exceeded current price ₹{auction.current_price:.2f} "
                    f"by more than 10x the minimum increment (₹{auction.min_increment:.2f}). Flagged for human review."
                ),
                status="flagged",
            )
            db.add(signal)

    @staticmethod
    def _close_single_auction(db: Session, auction: Auction, now: datetime) -> Optional[Order]:
        listing = db.get(Listing, auction.listing_id)
        title = listing.title if listing else "Auction Item"

        if auction.bid_count > 0 and auction.winner_id and auction.reserve_met:
            auction.status = AuctionStatus.SOLD.value
            existing_order = db.scalar(select(Order).where(Order.auction_id == auction.id))
            if not existing_order:
                order = Order(
                    auction_id=auction.id,
                    buyer_id=auction.winner_id,
                    seller_id=auction.seller_id,
                    amount=auction.current_price,
                    currency="INR",
                    status=OrderStatus.PENDING_PAYMENT.value,
                    payment_deadline=now + timedelta(hours=settings.DEFAULT_PAYMENT_DEADLINE_HOURS),
                )
                db.add(order)
                NotificationService.notify_auction_won(
                    db=db,
                    winner_id=auction.winner_id,
                    auction_id=auction.id,
                    title=title,
                    final_amount=f"{auction.current_price:.2f}",
                )
                NotificationService.notify_seller_sale(
                    db=db,
                    seller_id=auction.seller_id,
                    auction_id=auction.id,
                    title=title,
                    final_amount=f"{auction.current_price:.2f}",
                )
                return order
        else:
            auction.status = AuctionStatus.UNSOLD.value
        return None

    @staticmethod
    def reconcile_auctions(db: Session) -> List[Dict[str, Any]]:
        """
        Server-authoritative lifecycle reconciliation:
        1. Activate scheduled auctions whose starts_at <= now (and listing is approved).
        2. Close live/scheduled auctions whose ends_at <= now.
        """
        now = datetime.now(timezone.utc)
        events: List[Dict[str, Any]] = []

        # 1. Start scheduled auctions
        scheduled = db.scalars(
            select(Auction)
            .join(Listing, Auction.listing_id == Listing.id)
            .where(
                Auction.status == AuctionStatus.SCHEDULED.value,
                Listing.status == ListingStatus.APPROVED.value,
                Auction.starts_at <= now,
                Auction.ends_at > now,
            )
        ).all()
        for a in scheduled:
            a.status = AuctionStatus.LIVE.value

        # 2. Close expired live auctions
        expired = db.scalars(
            select(Auction).where(
                Auction.status.in_([AuctionStatus.LIVE.value, AuctionStatus.SCHEDULED.value]),
                Auction.ends_at <= now,
            )
        ).all()
        for a in expired:
            BiddingEngine._close_single_auction(db, a, now)
            events.append(
                {
                    "type": "auction_closed",
                    "auction_id": a.id,
                    "status": a.status,
                    "winner_id": a.winner_id,
                    "final_price": float(a.current_price),
                    "server_time": now.isoformat(),
                }
            )

        # 3. Expire overdue pending-payment orders
        overdue_orders = db.scalars(
            select(Order).where(
                Order.status == OrderStatus.PENDING_PAYMENT.value,
                Order.payment_deadline <= now,
            )
        ).all()
        for o in overdue_orders:
            o.status = OrderStatus.EXPIRED.value
            NotificationService.create(
                db=db,
                user_id=o.buyer_id,
                notif_type="order_expired",
                title="Order payment expired",
                message=f"Payment deadline passed for order #{o.id[:8]}.",
                link="/orders",
            )

        if scheduled or expired or overdue_orders:
            db.commit()
        return events
