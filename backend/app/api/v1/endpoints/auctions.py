from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_optional_user, require_roles
from app.core.database import get_db
from app.models.auction import Auction, AuctionStatus, Bid, Category, Listing, ListingStatus, Watchlist
from app.models.governance import Report
from app.models.user import User, UserRole
from app.schemas.auction import (
    AuctionDetailResponse,
    AuctionListResponse,
    BidCreateRequest,
    BidResponse,
    CategoryResponse,
)
from app.schemas.governance import ReportCreateRequest, ReportResponse
from app.services.bidding_engine import BiddingEngine
from app.utils.serializers import serialize_auction_detail, serialize_auction_summary
from app.websocket.manager import ws_manager

router = APIRouter(tags=["Marketplace & Bidding"])


@router.get("/categories", response_model=List[CategoryResponse])
def list_categories(db: Session = Depends(get_db)):
    cats = db.scalars(select(Category).order_by(Category.name.asc())).all()
    return [CategoryResponse.model_validate(c) for c in cats]


@router.get("/auctions", response_model=AuctionListResponse)
def list_auctions(
    q: Optional[str] = Query(default=None, max_length=120),
    category: Optional[str] = Query(default=None),
    status_filter: str = Query(default="live", alias="status"),
    sort: str = Query(default="ending_soon"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    BiddingEngine.reconcile_auctions(db)
    now = datetime.now(timezone.utc)

    base = (
        select(Auction)
        .join(Listing, Auction.listing_id == Listing.id)
        .options(
            selectinload(Auction.listing).selectinload(Listing.images),
            selectinload(Auction.listing).selectinload(Listing.category),
            selectinload(Auction.listing).selectinload(Listing.seller),
        )
        .where(Listing.status == ListingStatus.APPROVED.value)
    )

    if status_filter == "live":
        base = base.where(Auction.status == AuctionStatus.LIVE.value)
    elif status_filter == "upcoming":
        base = base.where(Auction.status == AuctionStatus.SCHEDULED.value)
    elif status_filter == "ending_soon":
        base = base.where(
            Auction.status == AuctionStatus.LIVE.value,
            Auction.ends_at <= now + timedelta(hours=24),
        )
    elif status_filter == "ended":
        base = base.where(Auction.status.in_([AuctionStatus.ENDED.value, AuctionStatus.SOLD.value, AuctionStatus.UNSOLD.value]))
    elif status_filter == "all":
        base = base.where(Auction.status != AuctionStatus.CANCELLED.value)

    if category:
        cat = db.scalar(select(Category).where(Category.slug == category))
        if cat:
            base = base.where(Listing.category_id == cat.id)

    if q:
        pattern = f"%{q.strip()}%"
        base = base.where(
            Listing.title.ilike(pattern)
            | Listing.description.ilike(pattern)
            | Listing.keywords.ilike(pattern)
        )

    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0

    if sort == "newest":
        base = base.order_by(Auction.created_at.desc())
    elif sort == "popular":
        base = base.order_by(Auction.bid_count.desc(), Auction.watcher_count.desc())
    elif sort == "price_asc":
        base = base.order_by(Auction.current_price.asc())
    elif sort == "price_desc":
        base = base.order_by(Auction.current_price.desc())
    else:
        base = base.order_by(Auction.ends_at.asc())

    auctions = db.scalars(base.offset((page - 1) * page_size).limit(page_size)).all()

    watched_ids = set()
    if current_user:
        watched_ids = set(
            db.scalars(select(Watchlist.auction_id).where(Watchlist.user_id == current_user.id)).all()
        )

    items = [serialize_auction_summary(db, a, watched_ids=watched_ids) for a in auctions]
    return AuctionListResponse(items=items, total=total, page=page, page_size=page_size, server_time=now)


@router.get("/auctions/my/bids")
def my_bid_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    bids = db.scalars(
        select(Bid).where(Bid.bidder_id == current_user.id).order_by(Bid.created_at.desc()).limit(50)
    ).all()
    results = []
    for b in bids:
        auction = db.get(Auction, b.auction_id)
        listing = db.get(Listing, auction.listing_id) if auction else None
        results.append(
            {
                "bid_id": b.id,
                "auction_id": b.auction_id,
                "auction_title": listing.title if listing else "Auction",
                "auction_status": auction.status if auction else "unknown",
                "amount": float(b.amount),
                "current_price": float(auction.current_price) if auction else 0,
                "is_winning": b.is_winning,
                "created_at": b.created_at.isoformat(),
            }
        )
    return results


@router.get("/auctions/{auction_id}", response_model=AuctionDetailResponse)
def get_auction_detail(
    auction_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    BiddingEngine.reconcile_auctions(db)
    auction = db.scalar(
        select(Auction)
        .options(
            selectinload(Auction.listing).selectinload(Listing.images),
            selectinload(Auction.listing).selectinload(Listing.category),
            selectinload(Auction.listing).selectinload(Listing.seller),
        )
        .where(Auction.id == auction_id)
    )
    if not auction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Auction not found")
    return serialize_auction_detail(db, auction, current_user_id=current_user.id if current_user else None)


@router.post("/auctions/{auction_id}/bids", response_model=BidResponse, status_code=status.HTTP_201_CREATED)
async def place_bid(
    auction_id: str,
    payload: BidCreateRequest,
    current_user: User = Depends(require_roles(UserRole.BUYER.value, UserRole.SELLER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    bid, _auction, ws_event = BiddingEngine.place_bid(
        db=db,
        auction_id=auction_id,
        bidder=current_user,
        amount=payload.amount,
        idempotency_key=payload.idempotency_key,
    )
    # Broadcast ONLY after DB transaction has committed
    await ws_manager.broadcast_to_auction(auction_id, ws_event)
    return BidResponse(
        id=bid.id,
        auction_id=bid.auction_id,
        bidder_id=bid.bidder_id,
        bidder_username=current_user.username,
        amount=bid.amount,
        is_winning=bid.is_winning,
        created_at=bid.created_at,
    )


@router.get("/watchlist")
def get_watchlist(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    BiddingEngine.reconcile_auctions(db)
    watched_ids = list(
        db.scalars(select(Watchlist.auction_id).where(Watchlist.user_id == current_user.id)).all()
    )
    if not watched_ids:
        return []
    auctions = db.scalars(
        select(Auction)
        .options(
            selectinload(Auction.listing).selectinload(Listing.images),
            selectinload(Auction.listing).selectinload(Listing.category),
            selectinload(Auction.listing).selectinload(Listing.seller),
        )
        .where(Auction.id.in_(watched_ids))
        .order_by(Auction.ends_at.asc())
    ).all()
    return [serialize_auction_summary(db, a, watched_ids=set(watched_ids)) for a in auctions]


@router.post("/auctions/{auction_id}/watch", status_code=status.HTTP_201_CREATED)
def watch_auction(
    auction_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    auction = db.get(Auction, auction_id)
    if not auction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Auction not found")
    existing = db.scalar(
        select(Watchlist).where(Watchlist.user_id == current_user.id, Watchlist.auction_id == auction_id)
    )
    if not existing:
        db.add(Watchlist(user_id=current_user.id, auction_id=auction_id))
        auction.watcher_count += 1
        db.commit()
    return {"watched": True, "watcher_count": auction.watcher_count}


@router.delete("/auctions/{auction_id}/watch")
def unwatch_auction(
    auction_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    auction = db.get(Auction, auction_id)
    if not auction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Auction not found")
    existing = db.scalar(
        select(Watchlist).where(Watchlist.user_id == current_user.id, Watchlist.auction_id == auction_id)
    )
    if existing:
        db.delete(existing)
        auction.watcher_count = max(0, auction.watcher_count - 1)
        db.commit()
    return {"watched": False, "watcher_count": auction.watcher_count}


@router.post("/reports", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.auction_id and not payload.reported_user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Must specify auction_id or reported_user_id")
    report = Report(
        reporter_id=current_user.id,
        auction_id=payload.auction_id,
        reported_user_id=payload.reported_user_id,
        reason=payload.reason.strip(),
        details=payload.details.strip(),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return ReportResponse.model_validate(report)
