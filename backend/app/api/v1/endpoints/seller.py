from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_roles
from app.core.config import settings
from app.core.database import get_db
from app.models.auction import Auction, AuctionStatus, Category, Listing, ListingImage, ListingStatus
from app.models.order import Order, OrderStatus
from app.models.user import User, UserRole
from app.schemas.auction import AuctionSummaryResponse, ListingCreateRequest, ListingUpdateRequest
from app.schemas.order import OrderFulfillmentUpdateRequest, OrderResponse
from app.services.notification_service import NotificationService
from app.utils.serializers import serialize_auction_summary

router = APIRouter(prefix="/seller", tags=["Seller Dashboard"])


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


@router.get("/listings", response_model=List[AuctionSummaryResponse])
def get_seller_listings(
    current_user: User = Depends(require_roles(UserRole.SELLER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    auctions = db.scalars(
        select(Auction)
        .options(
            selectinload(Auction.listing).selectinload(Listing.images),
            selectinload(Auction.listing).selectinload(Listing.category),
            selectinload(Auction.listing).selectinload(Listing.seller),
        )
        .where(Auction.seller_id == current_user.id)
        .order_by(Auction.created_at.desc())
    ).all()
    return [serialize_auction_summary(db, a) for a in auctions]


@router.post("/listings", response_model=AuctionSummaryResponse, status_code=status.HTTP_201_CREATED)
def create_listing(
    payload: ListingCreateRequest,
    current_user: User = Depends(require_roles(UserRole.SELLER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    category = db.get(Category, payload.category_id)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    now = datetime.now(timezone.utc)
    starts_at = _ensure_utc(payload.starts_at)
    ends_at = _ensure_utc(payload.ends_at)
    if ends_at <= now:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Auction end time must be in the future")

    if payload.submit_for_publish:
        listing_status = (
            ListingStatus.PENDING_REVIEW.value
            if settings.MODERATION_REQUIRED_BEFORE_PUBLISH
            else ListingStatus.APPROVED.value
        )
    else:
        listing_status = ListingStatus.DRAFT.value

    listing = Listing(
        seller_id=current_user.id,
        category_id=category.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        condition=payload.condition.strip(),
        location=payload.location.strip(),
        keywords=payload.keywords.strip(),
        status=listing_status,
        is_demo=False,
    )
    db.add(listing)
    db.flush()

    images_input = payload.images or [
        {"url": "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=900&auto=format&fit=crop", "alt_text": payload.title, "is_primary": True}
    ]
    for idx, img in enumerate(images_input):
        url = img.url if hasattr(img, "url") else img["url"]
        alt = img.alt_text if hasattr(img, "alt_text") else img.get("alt_text", "")
        is_p = img.is_primary if hasattr(img, "is_primary") else img.get("is_primary", idx == 0)
        db.add(
            ListingImage(
                listing_id=listing.id,
                url=url,
                alt_text=alt,
                sort_order=idx,
                is_primary=is_p or idx == 0,
            )
        )

    auction_status = (
        AuctionStatus.LIVE.value
        if (listing_status == ListingStatus.APPROVED.value and starts_at <= now < ends_at)
        else AuctionStatus.SCHEDULED.value
    )
    auction = Auction(
        listing_id=listing.id,
        seller_id=current_user.id,
        starting_price=payload.starting_price,
        reserve_price=payload.reserve_price,
        min_increment=payload.min_increment,
        current_price=payload.starting_price,
        status=auction_status,
        starts_at=starts_at,
        ends_at=ends_at,
        original_ends_at=ends_at,
        anti_snipe_window_seconds=payload.anti_snipe_window_seconds,
        anti_snipe_extension_seconds=payload.anti_snipe_extension_seconds,
        reserve_met=payload.reserve_price is None,
    )
    db.add(auction)
    db.commit()
    db.refresh(auction)
    return serialize_auction_summary(db, auction)


@router.patch("/listings/{listing_id}", response_model=AuctionSummaryResponse)
def update_listing(
    listing_id: str,
    payload: ListingUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.SELLER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    listing = db.get(Listing, listing_id)
    if not listing or (listing.seller_id != current_user.id and current_user.role != UserRole.ADMIN.value):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Listing not found")

    auction = db.scalar(select(Auction).where(Auction.listing_id == listing.id))
    if auction and auction.bid_count > 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot edit auction after bids have been placed")

    for field in ("title", "description", "condition", "location", "keywords", "category_id"):
        val = getattr(payload, field)
        if val is not None:
            setattr(listing, field, val.strip() if isinstance(val, str) else val)

    if auction:
        if payload.starting_price is not None:
            auction.starting_price = payload.starting_price
            auction.current_price = payload.starting_price
        if payload.reserve_price is not None:
            auction.reserve_price = payload.reserve_price
        if payload.min_increment is not None:
            auction.min_increment = payload.min_increment
        if payload.starts_at is not None:
            auction.starts_at = _ensure_utc(payload.starts_at)
        if payload.ends_at is not None:
            auction.ends_at = _ensure_utc(payload.ends_at)
            auction.original_ends_at = auction.ends_at
        if auction.ends_at <= auction.starts_at:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="ends_at must be after starts_at")

    db.commit()
    db.refresh(auction)
    return serialize_auction_summary(db, auction)


@router.post("/listings/{listing_id}/publish", response_model=AuctionSummaryResponse)
def publish_listing(
    listing_id: str,
    current_user: User = Depends(require_roles(UserRole.SELLER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    listing = db.get(Listing, listing_id)
    if not listing or (listing.seller_id != current_user.id and current_user.role != UserRole.ADMIN.value):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Listing not found")

    auction = db.scalar(select(Auction).where(Auction.listing_id == listing.id))
    now = datetime.now(timezone.utc)

    if settings.MODERATION_REQUIRED_BEFORE_PUBLISH:
        listing.status = ListingStatus.PENDING_REVIEW.value
    else:
        listing.status = ListingStatus.APPROVED.value
        if auction and _ensure_utc(auction.starts_at) <= now < _ensure_utc(auction.ends_at):
            auction.status = AuctionStatus.LIVE.value

    db.commit()
    db.refresh(auction)
    return serialize_auction_summary(db, auction)


@router.post("/uploads")
async def upload_listing_image(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(UserRole.SELLER.value, UserRole.ADMIN.value)),
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only image uploads are allowed")

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Image exceeds size limit")

    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    ext = os.path.splitext(file.filename or "image.jpg")[1] or ".jpg"
    filename = f"{uuid.uuid4().hex}{ext}"
    dest = upload_dir / filename
    dest.write_bytes(content)

    return {"url": f"/uploads/{filename}", "filename": filename}


@router.get("/orders", response_model=List[OrderResponse])
def get_seller_orders(
    current_user: User = Depends(require_roles(UserRole.SELLER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.payments))
        .where(Order.seller_id == current_user.id)
        .order_by(Order.created_at.desc())
    ).all()
    results = []
    for o in orders:
        auction = db.get(Auction, o.auction_id)
        listing = db.get(Listing, auction.listing_id) if auction else None
        resp = OrderResponse.model_validate(o)
        resp.auction_title = listing.title if listing else "Auction Item"
        results.append(resp)
    return results


@router.patch("/orders/{order_id}/fulfillment", response_model=OrderResponse)
def update_order_fulfillment(
    order_id: str,
    payload: OrderFulfillmentUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.SELLER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if not order or (order.seller_id != current_user.id and current_user.role != UserRole.ADMIN.value):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if order.status not in (OrderStatus.PAID.value, OrderStatus.PROCESSING.value, OrderStatus.SHIPPED.value):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Order must be paid before fulfillment updates")

    order.status = payload.status
    if payload.tracking_number is not None:
        order.tracking_number = payload.tracking_number.strip()

    NotificationService.create(
        db=db,
        user_id=order.buyer_id,
        notif_type="order_fulfillment",
        title=f"Order status updated: {payload.status.capitalize()}",
        message=f"Your order #{order.id[:8]} is now {payload.status}." + (f" Tracking: {order.tracking_number}" if order.tracking_number else ""),
        link="/orders",
    )
    db.commit()
    db.refresh(order)
    return OrderResponse.model_validate(order)
