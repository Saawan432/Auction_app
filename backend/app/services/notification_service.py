from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models.governance import Notification

logger = logging.getLogger("auction.notifications")


class NotificationService:
    @staticmethod
    def create(
        db: Session,
        user_id: str,
        notif_type: str,
        title: str,
        message: str,
        link: str = "",
        commit: bool = False,
    ) -> Notification:
        notif = Notification(
            user_id=user_id,
            type=notif_type,
            title=title,
            message=message,
            link=link,
            is_read=False,
        )
        db.add(notif)
        if commit:
            db.commit()
            db.refresh(notif)
        logger.info("Notification queued [%s] for user=%s: %s", notif_type, user_id, title)
        return notif

    @staticmethod
    def notify_outbid(db: Session, previous_bidder_id: str, auction_id: str, title: str, new_amount: str) -> None:
        NotificationService.create(
            db=db,
            user_id=previous_bidder_id,
            notif_type="outbid",
            title="You have been outbid",
            message=f"Someone placed a higher bid of ₹{new_amount} on '{title}'.",
            link=f"/auctions/{auction_id}",
        )

    @staticmethod
    def notify_auction_won(db: Session, winner_id: str, auction_id: str, title: str, final_amount: str) -> None:
        NotificationService.create(
            db=db,
            user_id=winner_id,
            notif_type="auction_won",
            title="Congratulations! You won the auction",
            message=f"You won '{title}' with a bid of ₹{final_amount}. Proceed to checkout to complete your order.",
            link="/orders",
        )

    @staticmethod
    def notify_seller_sale(db: Session, seller_id: str, auction_id: str, title: str, final_amount: str) -> None:
        NotificationService.create(
            db=db,
            user_id=seller_id,
            notif_type="seller_sale",
            title="Your auction has sold",
            message=f"'{title}' closed at ₹{final_amount}. Awaiting buyer payment.",
            link="/seller",
        )

    @staticmethod
    def notify_listing_moderation(
        db: Session,
        seller_id: str,
        listing_title: str,
        decision: str,
        notes: str = "",
    ) -> None:
        status_word = "approved" if decision == "approved" else "rejected"
        msg = f"Your listing '{listing_title}' was {status_word}."
        if notes:
            msg += f" Notes: {notes}"
        NotificationService.create(
            db=db,
            user_id=seller_id,
            notif_type=f"listing_{status_word}",
            title=f"Listing {status_word.capitalize()}",
            message=msg,
            link="/seller",
        )
