from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.models.auction import Auction
from app.services.bidding_engine import BiddingEngine
from tests.conftest import login_helper


def test_end_to_end_seller_to_checkout_and_fulfillment(client, db_session, seeded_users_and_auction):
    seller_token = login_helper(client, "seller@example.com", "SellerPass123!")
    buyer_token = login_helper(client, "buyer1@example.com", "BuyerPass123!")
    cat_id = seeded_users_and_auction["category"].id

    now = datetime.now(timezone.utc)
    create_res = client.post(
        "/api/v1/seller/listings",
        json={
            "title": "Studio Reference Monitor Pair",
            "description": "Balanced studio monitors in mint condition with XLR cables.",
            "category_id": cat_id,
            "condition": "Like New",
            "location": "Bengaluru, IN",
            "keywords": "audio,studio,monitor",
            "starting_price": 12000,
            "min_increment": 500,
            "starts_at": (now - timedelta(minutes=5)).isoformat(),
            "ends_at": (now + timedelta(hours=4)).isoformat(),
            "submit_for_publish": True,
        },
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert create_res.status_code == 201
    new_auction_id = create_res.json()["id"]

    # Buyer places winning bid
    bid_res = client.post(
        f"/api/v1/auctions/{new_auction_id}/bids",
        json={"amount": 12000},
        headers={"Authorization": f"Bearer {buyer_token}"},
    )
    assert bid_res.status_code == 201

    # Close auction
    db_auction = db_session.get(Auction, new_auction_id)
    db_auction.ends_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db_session.commit()
    BiddingEngine.reconcile_auctions(db_session)

    # Buyer sees order & completes sandbox checkout
    orders = client.get("/api/v1/orders", headers={"Authorization": f"Bearer {buyer_token}"}).json()
    assert len(orders) == 1
    order_id = orders[0]["id"]

    chk = client.post(
        f"/api/v1/orders/{order_id}/checkout",
        json={"shipping_address": "100 Indiranagar, Bengaluru 560038"},
        headers={"Authorization": f"Bearer {buyer_token}"},
    )
    assert chk.status_code == 200

    # Invalid webhook signature must fail
    bad_wh = client.post(
        "/api/v1/orders/webhook/provider",
        json={
            "event_id": "evt_1",
            "provider_payment_id": chk.json()["provider_payment_id"],
            "order_id": order_id,
            "status": "succeeded",
            "amount": 12000,
        },
        headers={"X-Webhook-Signature": "invalid_sig"},
    )
    assert bad_wh.status_code == 401

    # Valid sandbox confirmation succeeds
    confirm = client.post(
        f"/api/v1/orders/{order_id}/sandbox-confirm",
        headers={"Authorization": f"Bearer {buyer_token}"},
    )
    assert confirm.status_code == 200
    assert confirm.json()["status"] == "paid"

    # Seller updates fulfillment
    ship = client.patch(
        f"/api/v1/seller/orders/{order_id}/fulfillment",
        json={"status": "shipped", "tracking_number": "BLUEDART-998877"},
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert ship.status_code == 200
    assert ship.json()["status"] == "shipped"
    assert ship.json()["tracking_number"] == "BLUEDART-998877"


def test_ai_services_and_websocket_sync(client, seeded_users_and_auction):
    seller_token = login_helper(client, "seller@example.com", "SellerPass123!")

    # AI Listing Assist
    assist = client.post(
        "/api/v1/ai/listing-assist",
        json={"notes": "MacBook Pro 14 laptop 16GB RAM mint", "condition": "Like New", "image_urls": []},
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert assist.status_code == 200
    assert assist.json()["is_ai_generated"] is True
    assert "title" in assist.json()

    # AI Natural Language Search returns real DB records only
    search = client.post("/api/v1/ai/search", json={"query": "Find laptops under ₹50,000 ending today"})
    assert search.status_code == 200
    assert len(search.json()["results"]) >= 1
    assert search.json()["results"][0]["listing"]["title"] == "Test Laptop Pro 14"

    # AI Price Estimate does not fabricate when insufficient comparables
    est = client.post(
        "/api/v1/ai/price-estimate",
        json={"title": "Test Laptop Pro 14", "category_slug": "electronics", "condition": "Like New"},
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert est.status_code == 200
    assert est.json()["estimated_low"] is None
    assert est.json()["comparable_count"] == 0

    # WebSocket connection & ping/pong
    aid = seeded_users_and_auction["auction"].id
    with client.websocket_connect(f"/api/v1/ws/auctions/{aid}") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "connected"
        ws.send_text("ping")
        pong = ws.receive_json()
        assert pong["type"] == "pong"
