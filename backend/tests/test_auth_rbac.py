from __future__ import annotations

from app.services.email_service import email_service
from tests.conftest import login_helper


def test_register_verify_login_refresh_and_logout(client):
    email_service.outbox.clear()
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newbuyer@example.com",
            "username": "new_buyer",
            "password": "Password123!",
            "full_name": "New Buyer",
            "role": "buyer",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["email_verified"] is False
    assert len(email_service.outbox) == 1

    verify_token = email_service.outbox[0].token_preview
    ver = client.post("/api/v1/auth/verify-email", json={"token": verify_token})
    assert ver.status_code == 200
    assert ver.json()["email_verified"] is True

    login = client.post("/api/v1/auth/login", json={"email": "newbuyer@example.com", "password": "Password123!"})
    assert login.status_code == 200
    tokens = login.json()

    # Refresh token rotation
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert ref.status_code == 200
    new_tokens = ref.json()

    # Reusing old refresh token must fail
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert reuse.status_code == 401

    # Logout revokes session
    out = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert out.status_code == 204


def test_login_rate_limiting(client, seeded_users_and_auction):
    for _ in range(5):
        res = client.post("/api/v1/auth/login", json={"email": "buyer1@example.com", "password": "WrongPassword"})
        assert res.status_code == 401

    blocked = client.post("/api/v1/auth/login", json={"email": "buyer1@example.com", "password": "BuyerPass123!"})
    assert blocked.status_code == 429


def test_rbac_boundaries(client, seeded_users_and_auction):
    buyer_token = login_helper(client, "buyer1@example.com", "BuyerPass123!")
    seller_token = login_helper(client, "seller@example.com", "SellerPass123!")
    admin_token = login_helper(client, "admin@example.com", "AdminPass123!")

    # Guest cannot bid
    aid = seeded_users_and_auction["auction"].id
    assert client.post(f"/api/v1/auctions/{aid}/bids", json={"amount": 1000}).status_code == 401

    # Buyer cannot access seller or admin endpoints
    assert client.get("/api/v1/seller/listings", headers={"Authorization": f"Bearer {buyer_token}"}).status_code == 403
    assert client.get("/api/v1/admin/stats", headers={"Authorization": f"Bearer {buyer_token}"}).status_code == 403

    # Seller cannot access admin endpoints
    assert client.get("/api/v1/admin/stats", headers={"Authorization": f"Bearer {seller_token}"}).status_code == 403

    # Admin can access admin stats
    assert client.get("/api/v1/admin/stats", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200
