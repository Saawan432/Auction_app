from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from app.models.auction import Auction, AuctionStatus
from app.services.bidding_engine import BiddingEngine
from tests.conftest import TestingSessionLocal, login_helper


def test_bidding_lifecycle_and_constraints(client, seeded_users_and_auction):
    auction = seeded_users_and_auction["auction"]
    buyer1_token = login_helper(client, "buyer1@example.com", "BuyerPass123!")
    seller_token = login_helper(client, "seller@example.com", "SellerPass123!")

    # Seller cannot bid on own auction
    res_self = client.post(
        f"/api/v1/auctions/{auction.id}/bids",
        json={"amount": 1000},
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert res_self.status_code == 403

    # Bid below starting price rejected
    res_low = client.post(
        f"/api/v1/auctions/{auction.id}/bids",
        json={"amount": 500},
        headers={"Authorization": f"Bearer {buyer1_token}"},
    )
    assert res_low.status_code == 422

    # Valid first bid at starting price
    res_ok = client.post(
        f"/api/v1/auctions/{auction.id}/bids",
        json={"amount": 1000, "idempotency_key": "idem-bid-1"},
        headers={"Authorization": f"Bearer {buyer1_token}"},
    )
    assert res_ok.status_code == 201
    assert float(res_ok.json()["amount"]) == 1000.0

    # Idempotent duplicate submission returns same bid without incrementing bid_count
    res_dup = client.post(
        f"/api/v1/auctions/{auction.id}/bids",
        json={"amount": 1000, "idempotency_key": "idem-bid-1"},
        headers={"Authorization": f"Bearer {buyer1_token}"},
    )
    assert res_dup.status_code == 201
    assert res_dup.json()["id"] == res_ok.json()["id"]

    detail = client.get(f"/api/v1/auctions/{auction.id}").json()
    assert detail["bid_count"] == 1
    assert float(detail["next_minimum_bid"]) == 1100.0

    # Invalid increment (< 1100) rejected
    res_bad_inc = client.post(
        f"/api/v1/auctions/{auction.id}/bids",
        json={"amount": 1050},
        headers={"Authorization": f"Bearer {buyer1_token}"},
    )
    assert res_bad_inc.status_code == 422


def test_anti_sniping_and_expiration_closure(client, db_session, seeded_users_and_auction):
    auction = seeded_users_and_auction["auction"]
    buyer1_token = login_helper(client, "buyer1@example.com", "BuyerPass123!")

    # Set ends_at to 30 seconds from now (inside 120s anti-snipe window)
    db_auction = db_session.get(Auction, auction.id)
    original_end = datetime.now(timezone.utc) + timedelta(seconds=30)
    db_auction.ends_at = original_end
    db_session.commit()

    res = client.post(
        f"/api/v1/auctions/{auction.id}/bids",
        json={"amount": 1000},
        headers={"Authorization": f"Bearer {buyer1_token}"},
    )
    assert res.status_code == 201

    detail = client.get(f"/api/v1/auctions/{auction.id}").json()
    new_end = datetime.fromisoformat(detail["ends_at"].replace("Z", "+00:00"))
    if new_end.tzinfo is None:
        new_end = new_end.replace(tzinfo=timezone.utc)
    assert new_end > original_end

    # Force expiration and reconcile
    db_session.expire_all()
    db_auction = db_session.get(Auction, auction.id)
    db_auction.ends_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    db_session.commit()

    BiddingEngine.reconcile_auctions(db_session)
    db_session.refresh(db_auction)
    assert db_auction.status == AuctionStatus.SOLD.value
    assert db_auction.winner_id == seeded_users_and_auction["buyer1"].id

    # Bidding on closed auction is rejected
    res_closed = client.post(
        f"/api/v1/auctions/{auction.id}/bids",
        json={"amount": 1200},
        headers={"Authorization": f"Bearer {buyer1_token}"},
    )
    assert res_closed.status_code == 400


def test_concurrent_bids_integrity(client, seeded_users_and_auction):
    auction = seeded_users_and_auction["auction"]
    buyer1_token = login_helper(client, "buyer1@example.com", "BuyerPass123!")
    buyer2_token = login_helper(client, "buyer2@example.com", "BuyerPass123!")

    def submit_bid(token: str, amount: float):
        return client.post(
            f"/api/v1/auctions/{auction.id}/bids",
            json={"amount": amount},
            headers={"Authorization": f"Bearer {token}"},
        )

    # Fire two simultaneous bids at the same minimum price (1000)
    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(submit_bid, buyer1_token, 1000.0)
        f2 = pool.submit(submit_bid, buyer2_token, 1000.0)
        r1 = f1.result()
        r2 = f2.result()

    statuses = sorted([r1.status_code, r2.status_code])
    # Exactly one must succeed (201); the other must be rejected (409 conflict or 422 increment too low)
    assert 201 in statuses
    assert statuses[0] in (201,) and statuses[1] in (409, 422)

    db = TestingSessionLocal()
    try:
        refreshed = db.get(Auction, auction.id)
        assert refreshed.bid_count == 1
        assert float(refreshed.current_price) == 1000.0
    finally:
        db.close()
