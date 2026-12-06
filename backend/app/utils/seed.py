from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models.auction import Auction, AuctionStatus, Bid, Category, Listing, ListingImage, ListingStatus
from app.models.governance import Notification
from app.models.order import Order, OrderStatus
from app.models.user import User, UserRole, UserStatus

logger = logging.getLogger("auction.seed")


def seed_database(db: Session, force_if_empty: bool = True) -> None:
    if force_if_empty and (db.scalar(select(func.count(User.id))) or 0) > 0:
        return

    now = datetime.now(timezone.utc)

    # 1. Demo Users (Buyer, Seller, Admin)
    admin = User(
        email="admin@aurelia.demo",
        username="aurelia_admin",
        hashed_password=get_password_hash("AdminPass123!"),
        full_name="Aurelia Platform Admin",
        role=UserRole.ADMIN.value,
        status=UserStatus.ACTIVE.value,
        email_verified=True,
        location="Bengaluru, IN",
        avatar_url="https://api.dicebear.com/7.x/initials/svg?seed=AA",
    )
    seller = User(
        email="seller@aurelia.demo",
        username="curated_vault",
        hashed_password=get_password_hash("SellerPass123!"),
        full_name="Rohan Kapoor (Demo Seller)",
        role=UserRole.SELLER.value,
        status=UserStatus.ACTIVE.value,
        email_verified=True,
        location="Mumbai, IN",
        bio="Verified collector of fine timepieces, studio electronics, and heritage design.",
        avatar_url="https://api.dicebear.com/7.x/initials/svg?seed=RK",
    )
    buyer = User(
        email="buyer@aurelia.demo",
        username="arjun_collector",
        hashed_password=get_password_hash("BuyerPass123!"),
        full_name="Arjun Mehta (Demo Buyer)",
        role=UserRole.BUYER.value,
        status=UserStatus.ACTIVE.value,
        email_verified=True,
        location="New Delhi, IN",
        avatar_url="https://api.dicebear.com/7.x/initials/svg?seed=AM",
    )
    buyer2 = User(
        email="priya@aurelia.demo",
        username="priya_bids",
        hashed_password=get_password_hash("BuyerPass123!"),
        full_name="Priya Nair (Demo Buyer)",
        role=UserRole.BUYER.value,
        status=UserStatus.ACTIVE.value,
        email_verified=True,
        location="Hyderabad, IN",
        avatar_url="https://api.dicebear.com/7.x/initials/svg?seed=PN",
    )
    db.add_all([admin, seller, buyer, buyer2])
    db.flush()

    # 2. Categories
    cat_specs = [
        ("Electronics & Audio", "electronics", "Laptops, cameras, studio gear, and flagship tech", "hardware-chip-outline"),
        ("Watches & Jewelry", "watches-jewelry", "Mechanical timepieces, chronographs, and fine jewelry", "watch-outline"),
        ("Collectibles & Art", "collectibles-art", "Limited editions, vinyl, prints, and memorabilia", "color-palette-outline"),
        ("Fashion & Luxury", "fashion-luxury", "Designer accessories, leather goods, and footwear", "bag-handle-outline"),
        ("Home & Living", "home-living", "Mid-century furniture, espresso machines, and decor", "home-outline"),
    ]
    categories = {}
    for name, slug, desc, icon in cat_specs:
        c = Category(name=name, slug=slug, description=desc, icon=icon)
        db.add(c)
        categories[slug] = c
    db.flush()

    # 3. Demo Listings & Auctions
    demo_items = [
        {
            "title": "[DEMO] MacBook Pro 14\" M3 Pro (18GB / 512GB) — Space Black",
            "description": "Mint-condition studio laptop with 98% battery health, original MagSafe charger, and AppleCare+ documentation.",
            "cat": "electronics",
            "condition": "Like New",
            "location": "Mumbai, IN",
            "keywords": "laptop,macbook,apple,m3,studio",
            "start": Decimal("75000.00"),
            "current": Decimal("82500.00"),
            "inc": Decimal("1500.00"),
            "reserve": Decimal("80000.00"),
            "status": AuctionStatus.LIVE.value,
            "starts_offset_h": -12,
            "ends_offset_h": 3,
            "img": "https://images.unsplash.com/photo-1517336714731-489689fd1ca8?w=1000&auto=format&fit=crop",
            "bids": [(buyer, Decimal("78000.00")), (buyer2, Decimal("81000.00")), (buyer, Decimal("82500.00"))],
        },
        {
            "title": "[DEMO] Omega Speedmaster Automatic Chronograph — 1999 Box & Papers",
            "description": "Iconic stainless-steel chronograph serviced in 2025. Includes original red presentation box and warranty card.",
            "cat": "watches-jewelry",
            "condition": "Used - Excellent",
            "location": "New Delhi, IN",
            "keywords": "watch,omega,speedmaster,chronograph,luxury",
            "start": Decimal("180000.00"),
            "current": Decimal("205000.00"),
            "inc": Decimal("5000.00"),
            "reserve": Decimal("195000.00"),
            "status": AuctionStatus.LIVE.value,
            "starts_offset_h": -24,
            "ends_offset_h": 1,
            "img": "https://images.unsplash.com/photo-1523170335258-f5ed11844a49?w=1000&auto=format&fit=crop",
            "bids": [(buyer2, Decimal("190000.00")), (buyer, Decimal("205000.00"))],
        },
        {
            "title": "[DEMO] Sony Alpha A7 IV Mirrorless Body + 24-70mm GM Lens",
            "description": "Low shutter count (4,200 actuations). Includes dual batteries, peak design strap, and original packaging.",
            "cat": "electronics",
            "condition": "Like New",
            "location": "Bengaluru, IN",
            "keywords": "camera,sony,mirrorless,photography,lens",
            "start": Decimal("95000.00"),
            "current": Decimal("104000.00"),
            "inc": Decimal("2000.00"),
            "reserve": None,
            "status": AuctionStatus.LIVE.value,
            "starts_offset_h": -8,
            "ends_offset_h": 18,
            "img": "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=1000&auto=format&fit=crop",
            "bids": [(buyer, Decimal("98000.00")), (buyer2, Decimal("104000.00"))],
        },
        {
            "title": "[DEMO] Breville Barista Express Espresso Machine — Brushed Steel",
            "description": "Integrated conical burr grinder with PID temperature control. Descaled monthly and includes tamper & pitcher.",
            "cat": "home-living",
            "condition": "Used - Good",
            "location": "Pune, IN",
            "keywords": "espresso,coffee,breville,kitchen,home",
            "start": Decimal("24000.00"),
            "current": Decimal("27500.00"),
            "inc": Decimal("500.00"),
            "reserve": Decimal("26000.00"),
            "status": AuctionStatus.LIVE.value,
            "starts_offset_h": -6,
            "ends_offset_h": 8,
            "img": "https://images.unsplash.com/photo-1517668808822-9ebb02f2a0e6?w=1000&auto=format&fit=crop",
            "bids": [(buyer2, Decimal("27500.00"))],
        },
        {
            "title": "[DEMO] ThinkPad X1 Carbon Gen 11 — 16GB RAM / 1TB SSD",
            "description": "Ultralight carbon-fiber business laptop, clean keyboard, 2.8K OLED display, USB-C charger included.",
            "cat": "electronics",
            "condition": "Used - Excellent",
            "location": "Hyderabad, IN",
            "keywords": "laptop,thinkpad,lenovo,ultrabook",
            "start": Decimal("32000.00"),
            "current": Decimal("36500.00"),
            "inc": Decimal("1000.00"),
            "reserve": None,
            "status": AuctionStatus.LIVE.value,
            "starts_offset_h": -4,
            "ends_offset_h": 5,
            "img": "https://images.unsplash.com/photo-1588872657578-7efd1f1555ed?w=1000&auto=format&fit=crop",
            "bids": [(buyer, Decimal("36500.00"))],
        },
        {
            "title": "[DEMO] Signed Abstract Lithograph Print — Numbered 14/50",
            "description": "Archival museum-grade framing with UV-protective glass and certificate of authenticity.",
            "cat": "collectibles-art",
            "condition": "New",
            "location": "Kolkata, IN",
            "keywords": "art,print,signed,collectible,framed",
            "start": Decimal("15000.00"),
            "current": Decimal("15000.00"),
            "inc": Decimal("500.00"),
            "reserve": None,
            "status": AuctionStatus.SCHEDULED.value,
            "starts_offset_h": 6,
            "ends_offset_h": 72,
            "img": "https://images.unsplash.com/photo-1579783902614-a3fb3927b6a5?w=1000&auto=format&fit=crop",
            "bids": [],
        },
        {
            "title": "[DEMO] Heritage Full-Grain Leather Weekender Duffle",
            "description": "Hand-stitched vegetable-tanned leather travel bag with solid brass hardware and detachable shoulder strap.",
            "cat": "fashion-luxury",
            "condition": "Like New",
            "location": "Jaipur, IN",
            "keywords": "leather,bag,travel,luxury,weekender",
            "start": Decimal("12000.00"),
            "current": Decimal("12000.00"),
            "inc": Decimal("500.00"),
            "reserve": None,
            "status": AuctionStatus.SCHEDULED.value,
            "starts_offset_h": 12,
            "ends_offset_h": 96,
            "img": "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=1000&auto=format&fit=crop",
            "bids": [],
        },
    ]

    for item in demo_items:
        listing = Listing(
            seller_id=seller.id,
            category_id=categories[item["cat"]].id,
            title=item["title"],
            description=item["description"],
            condition=item["condition"],
            location=item["location"],
            keywords=item["keywords"],
            status=ListingStatus.APPROVED.value,
            is_demo=True,
        )
        db.add(listing)
        db.flush()

        db.add(
            ListingImage(
                listing_id=listing.id,
                url=item["img"],
                alt_text=item["title"],
                sort_order=0,
                is_primary=True,
            )
        )

        starts_at = now + timedelta(hours=item["starts_offset_h"])
        ends_at = now + timedelta(hours=item["ends_offset_h"])
        auction = Auction(
            listing_id=listing.id,
            seller_id=seller.id,
            starting_price=item["start"],
            reserve_price=item["reserve"],
            min_increment=item["inc"],
            current_price=item["current"],
            bid_count=len(item["bids"]),
            watcher_count=len(item["bids"]) + 2,
            status=item["status"],
            starts_at=starts_at,
            ends_at=ends_at,
            original_ends_at=ends_at,
            reserve_met=item["reserve"] is None or item["current"] >= item["reserve"],
        )
        db.add(auction)
        db.flush()

        last_bid = None
        for idx, (bidder_user, amt) in enumerate(item["bids"]):
            is_win = idx == len(item["bids"]) - 1
            b = Bid(
                auction_id=auction.id,
                bidder_id=bidder_user.id,
                amount=amt,
                is_winning=is_win,
                created_at=now - timedelta(minutes=(len(item["bids"]) - idx) * 15),
            )
            db.add(b)
            db.flush()
            if is_win:
                last_bid = b

        if last_bid:
            auction.winner_id = last_bid.bidder_id
            auction.winning_bid_id = last_bid.id

    # 4. Seed one completed SOLD auction + pending order for buyer checkout demo
    sold_listing = Listing(
        seller_id=seller.id,
        category_id=categories["electronics"].id,
        title="[DEMO] Sennheiser HD 660S2 Audiophile Headphones",
        description="Completed demo auction ready for sandbox checkout demonstration.",
        condition="Like New",
        location="Mumbai, IN",
        keywords="headphones,audio,sennheiser",
        status=ListingStatus.APPROVED.value,
        is_demo=True,
    )
    db.add(sold_listing)
    db.flush()
    db.add(
        ListingImage(
            listing_id=sold_listing.id,
            url="https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=1000&auto=format&fit=crop",
            alt_text=sold_listing.title,
            sort_order=0,
            is_primary=True,
        )
    )
    sold_auction = Auction(
        listing_id=sold_listing.id,
        seller_id=seller.id,
        starting_price=Decimal("22000.00"),
        min_increment=Decimal("500.00"),
        current_price=Decimal("26500.00"),
        bid_count=1,
        status=AuctionStatus.SOLD.value,
        starts_at=now - timedelta(days=3),
        ends_at=now - timedelta(hours=2),
        original_ends_at=now - timedelta(hours=2),
        winner_id=buyer.id,
        reserve_met=True,
    )
    db.add(sold_auction)
    db.flush()
    sold_bid = Bid(auction_id=sold_auction.id, bidder_id=buyer.id, amount=Decimal("26500.00"), is_winning=True)
    db.add(sold_bid)
    db.flush()
    sold_auction.winning_bid_id = sold_bid.id

    db.add(
        Order(
            auction_id=sold_auction.id,
            buyer_id=buyer.id,
            seller_id=seller.id,
            amount=Decimal("26500.00"),
            currency="INR",
            status=OrderStatus.PENDING_PAYMENT.value,
            payment_deadline=now + timedelta(hours=46),
        )
    )
    db.add(
        Notification(
            user_id=buyer.id,
            type="auction_won",
            title="Demo Order Ready for Checkout",
            message="You won '[DEMO] Sennheiser HD 660S2 Audiophile Headphones' for ₹26,500.00. Test sandbox checkout in Orders.",
            link="/orders",
        )
    )

    db.commit()
    logger.info("Database seeded with demo users, categories, auctions, and sample order.")


def reset_and_seed() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db, force_if_empty=False)
    finally:
        db.close()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db, force_if_empty=True)
    finally:
        db.close()
