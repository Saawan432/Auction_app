from __future__ import annotations

import hashlib
import hmac
import json
from typing import List

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.models.auction import Auction, Listing
from app.models.order import Order, Payment, PaymentStatus
from app.models.user import User, UserRole
from app.schemas.order import (
    CheckoutRequest,
    OrderResponse,
    PaymentResponse,
    RefundRequest,
    WebhookEventRequest,
)
from app.services.payment_service import PaymentService, get_payment_provider

router = APIRouter(prefix="/orders", tags=["Orders & Payments"])


@router.get("", response_model=List[OrderResponse])
def list_my_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.payments))
        .where(Order.buyer_id == current_user.id)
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


@router.post("/{order_id}/checkout", response_model=PaymentResponse)
def initiate_checkout(
    order_id: str,
    payload: CheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    payment = PaymentService.initiate_checkout(
        db=db,
        order=order,
        buyer_id=current_user.id,
        shipping_address=payload.shipping_address,
        idempotency_key=payload.idempotency_key,
    )
    return PaymentResponse.model_validate(payment)


@router.post("/webhook/provider", response_model=OrderResponse)
async def payment_webhook(
    request: Request,
    x_webhook_signature: str = Header(default=""),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    provider = get_payment_provider()
    if not provider.verify_webhook_signature(raw_body, x_webhook_signature):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature")

    data = WebhookEventRequest.model_validate(json.loads(raw_body.decode("utf-8")))
    order = PaymentService.process_webhook_event(
        db=db,
        provider_payment_id=data.provider_payment_id,
        order_id=data.order_id,
        event_status=data.status,
        amount=data.amount,
    )
    return OrderResponse.model_validate(order)


@router.post("/{order_id}/sandbox-confirm", response_model=OrderResponse)
def sandbox_confirm_payment(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Development-only helper: signs and dispatches a verified sandbox webhook internally
    so developers can test the full checkout -> webhook -> paid order flow locally.
    Disabled in production.
    """
    if settings.ENVIRONMENT == "production" or settings.PAYMENT_PROVIDER != "mock_sandbox":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sandbox confirmation disabled in production")

    order = db.get(Order, order_id)
    if not order or order.buyer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    payment = db.scalar(
        select(Payment).where(Payment.order_id == order.id, Payment.status == PaymentStatus.PENDING.value).order_by(Payment.created_at.desc())
    )
    if not payment:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No pending sandbox payment found; initiate checkout first")

    payload_bytes = json.dumps(
        {
            "event_id": f"evt_{payment.id}",
            "provider_payment_id": payment.provider_payment_id,
            "order_id": order.id,
            "status": "succeeded",
            "amount": float(order.amount),
        }
    ).encode("utf-8")
    sig = hmac.new(settings.PAYMENT_WEBHOOK_SECRET.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    if not get_payment_provider().verify_webhook_signature(payload_bytes, sig):
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Signature verification failed")

    updated_order = PaymentService.process_webhook_event(
        db=db,
        provider_payment_id=payment.provider_payment_id,
        order_id=order.id,
        event_status="succeeded",
        amount=order.amount,
    )
    return OrderResponse.model_validate(updated_order)


@router.post("/{order_id}/refund")
def refund_order(
    order_id: str,
    payload: RefundRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN.value, UserRole.SELLER.value)),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if current_user.role != UserRole.ADMIN.value and order.seller_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to refund this order")
    refund = PaymentService.issue_refund(db, order, payload.reason, payload.amount)
    return {"refund_id": refund.id, "status": refund.status, "amount": float(refund.amount)}
