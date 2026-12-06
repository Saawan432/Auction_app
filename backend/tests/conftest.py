from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["ENVIRONMENT"] = "test"
os.environ["MODERATION_REQUIRED_BEFORE_PUBLISH"] = "false"

from app.core.database import Base, SessionLocal as TestingSessionLocal, engine as TEST_ENGINE, get_db
from app.core.redis_client import cache_client
from app.core.security import get_password_hash
from app.main import app
from app.models.auction import Auction, AuctionStatus, Category, Listing, ListingStatus
from app.models.user import User, UserRole, UserStatus


@pytest.fixture(autouse=True)
def reset_db():
    with TEST_ENGINE.begin() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
        Base.metadata.drop_all(bind=conn)
        Base.metadata.create_all(bind=conn)
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")
    cache_client._memory._kv.clear()
    cache_client._memory._counters.clear()
    yield


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture()
def db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def seeded_users_and_auction(db_session):
    now = datetime.now(timezone.utc)
    admin = User(
        email="admin@example.com",
        username="test_admin",
        hashed_password=get_password_hash("AdminPass123!"),
        full_name="Test Admin",
        role=UserRole.ADMIN.value,
        status=UserStatus.ACTIVE.value,
        email_verified=True,
    )
    seller = User(
        email="seller@example.com",
        username="test_seller",
        hashed_password=get_password_hash("SellerPass123!"),
        full_name="Test Seller",
        role=UserRole.SELLER.value,
        status=UserStatus.ACTIVE.value,
        email_verified=True,
    )
    buyer1 = User(
        email="buyer1@example.com",
        username="test_buyer1",
        hashed_password=get_password_hash("BuyerPass123!"),
        full_name="Test Buyer 1",
        role=UserRole.BUYER.value,
        status=UserStatus.ACTIVE.value,
        email_verified=True,
    )
    buyer2 = User(
        email="buyer2@example.com",
        username="test_buyer2",
        hashed_password=get_password_hash("BuyerPass123!"),
        full_name="Test Buyer 2",
        role=UserRole.BUYER.value,
        status=UserStatus.ACTIVE.value,
        email_verified=True,
    )
    cat = Category(name="Electronics", slug="electronics", description="Tech", icon="hardware-chip-outline")
    db_session.add_all([admin, seller, buyer1, buyer2, cat])
    db_session.flush()

    listing = Listing(
        seller_id=seller.id,
        category_id=cat.id,
        title="Test Laptop Pro 14",
        description="High-performance test laptop",
        condition="Like New",
        location="Mumbai, IN",
        keywords="laptop,pro",
        status=ListingStatus.APPROVED.value,
    )
    db_session.add(listing)
    db_session.flush()

    auction = Auction(
        listing_id=listing.id,
        seller_id=seller.id,
        starting_price=Decimal("1000.00"),
        min_increment=Decimal("100.00"),
        current_price=Decimal("1000.00"),
        status=AuctionStatus.LIVE.value,
        starts_at=now - timedelta(hours=1),
        ends_at=now + timedelta(hours=2),
        original_ends_at=now + timedelta(hours=2),
        anti_snipe_window_seconds=120,
        anti_snipe_extension_seconds=120,
        reserve_met=True,
    )
    db_session.add(auction)
    db_session.commit()
    db_session.refresh(auction)

    return {
        "admin": admin,
        "seller": seller,
        "buyer1": buyer1,
        "buyer2": buyer2,
        "category": cat,
        "listing": listing,
        "auction": auction,
    }


def login_helper(client: TestClient, email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]
