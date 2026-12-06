from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, Set

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auction import Auction, Bid, Listing, Watchlist
from app.models.user import User
from app.schemas.auction import (
    AuctionDetailResponse,
    AuctionSummaryResponse,
    BidResponse,
    CategoryResponse,
    ListingImageResponse,
    ListingResponse,
)
from app.schemas.auth import PublicSellerResponse
from app.services.bidding_engine import BiddingEngine


def serialize_auction_summary(
    db: Session,
    auction: Auction,
    watched_ids: Optional[Set[str]] = None,
    current_user_id: Optional[str] = None,
) -> AuctionSummaryResponse:
    listing = auction.listing or db.get(Listing, auction.listing_id)
    seller = listing.seller if listing else db.get(User, auction.seller_id)

    is_watched = False
    if watched_ids is not None:
        is_watched = auction.id in watched_ids
    elif current_user_id:
        is_watched = (
            db.scalar(
                select(Watchlist.id).where(
                    Watchlist.user_id == current_user_id,
                    Watchlist.auction_id == auction.id,
                )
            )
            is not None
        )

    listing_resp = ListingResponse(
        id=listing.id,
        seller_id=listing.seller_id,
        category_id=listing.category_id,
        title=listing.title,
        description=listing.description,
        condition=listing.condition,
        location=listing.location,
        keywords=listing.keywords,
        status=listing.status,
        moderation_notes=listing.moderation_notes,
        is_demo=listing.is_demo,
        created_at=listing.created_at,
        updated_at=listing.updated_at,
        category=CategoryResponse.model_validate(listing.category) if listing.category else None,
        images=[ListingImageResponse.model_validate(img) for img in listing.images],
        seller=PublicSellerResponse.model_validate(seller) if seller else None,
    )

    return AuctionSummaryResponse(
        id=auction.id,
        listing_id=auction.listing_id,
        seller_id=auction.seller_id,
        starting_price=auction.starting_price,
        min_increment=auction.min_increment,
        current_price=auction.current_price,
        next_minimum_bid=BiddingEngine.compute_next_minimum_bid(auction),
        bid_count=auction.bid_count,
        watcher_count=auction.watcher_count,
        status=auction.status,
        starts_at=auction.starts_at,
        ends_at=auction.ends_at,
        reserve_met=auction.reserve_met,
        has_reserve=auction.reserve_price is not None,
        winner_id=auction.winner_id,
        server_time=datetime.now(timezone.utc),
        is_watched=is_watched,
        listing=listing_resp,
    )


def serialize_auction_detail(
    db: Session,
    auction: Auction,
    current_user_id: Optional[str] = None,
) -> AuctionDetailResponse:
    summary = serialize_auction_summary(db, auction, current_user_id=current_user_id)
    bids = db.scalars(
        select(Bid).where(Bid.auction_id == auction.id).order_by(Bid.created_at.desc()).limit(50)
    ).all()

    bid_responses = []
    for b in bids:
        bidder = db.get(User, b.bidder_id)
        bid_responses.append(
            BidResponse(
                id=b.id,
                auction_id=b.auction_id,
                bidder_id=b.bidder_id,
                bidder_username=bidder.username if bidder else "bidder",
                amount=b.amount,
                is_winning=b.is_winning,
                created_at=b.created_at,
            )
        )

    return AuctionDetailResponse(
        **summary.model_dump(),
        anti_snipe_window_seconds=auction.anti_snipe_window_seconds,
        anti_snipe_extension_seconds=auction.anti_snipe_extension_seconds,
        bids=bid_responses,
    )
