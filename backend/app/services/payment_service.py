from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Optional

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.order import Order, OrderStatus, Payment, PaymentStatus, Refund
from app.services.notification_service import NotificationService


class PaymentProvider:
    name: str = "base"

    def create_checkout(self, order: Order, idempotency_key: Optional[str]) -> Dict[str, Any]:
        raise NotImplementedError

    def verify_webhook_signature(self, payload_bytes: bytes, signature: str) -> bool:
        raise NotImplementedError

    def refund(self, payment: Payment, amount: Decimal, reason: str) -> Dict[str, Any]:
        raise NotImplementedError


class MockSandboxPaymentProvider(PaymentProvider):
    """
    Development sandbox payment adapter.
    Simulates provider checkout & webhook signatures without storing card details or charging real funds.
    """

    name = "mock_sandbox"

    def create_checkout(self, order: Order, idempotency_key: Optional[str]) -> Dict[str, Any]:
        provider_payment_id = f"mock_pay_{uuid.uuid4().hex[:16]}"
        return {
            "provider": self.name,
            "provider_payment_id": provider_payment_id,
            "status": PaymentStatus.PENDING.value,
            "is_sandbox": True,
        }

    def verify_webhook_signature(self, payload_bytes: bytes, signature: str) -> bool:
        expected = hmac.new(
            settings.PAYMENT_WEBHOOK_SECRET.encode("utf-8"),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    def refund(self, payment: Payment, amount: Decimal, reason: str) -> Dict[str, Any]:
        return {
            "provider_refund_id": f"mock_ref_{uuid.uuid4().hex[:16]}",
            "status": "succeeded",
            "amount": float(amount),
            "reason": reason,
        }


class RazorpayPaymentProvider(PaymentProvider):
    """
    Razorpay payment gateway integration using Razorpay Orders & Refunds REST APIs.
    """

    name = "razorpay"
    base_url = "https://api.razorpay.com/v1"

    def create_checkout(self, order: Order, idempotency_key: Optional[str]) -> Dict[str, Any]:
        amount_paise = int((order.amount * Decimal("100")).quantize(Decimal("1")))
        payload = {
            "amount": amount_paise,
            "currency": order.currency or "INR",
            "receipt": order.id[:40],
            "notes": {
                "order_id": order.id,
                "auction_id": order.auction_id,
                "buyer_id": order.buyer_id,
            },
        }
        try:
            resp = httpx.post(
                f"{self.base_url}/orders",
                auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
                json=payload,
                timeout=15.0,
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Razorpay order creation failed: {exc}",
            ) from exc

        return {
            "provider": self.name,
            "provider_payment_id": data["id"],
            "razorpay_order_id": data["id"],
            "razorpay_key_id": settings.RAZORPAY_KEY_ID,
            "status": PaymentStatus.PENDING.value,
            "is_sandbox": False,
        }

    def verify_checkout_signature(
        self, razorpay_order_id: str, razorpay_payment_id: str, signature: str
    ) -> bool:
        expected = hmac.new(
            settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
            f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    def verify_webhook_signature(self, payload_bytes: bytes, signature: str) -> bool:
        secret = settings.RAZORPAY_WEBHOOK_SECRET or settings.PAYMENT_WEBHOOK_SECRET
        expected = hmac.new(
            secret.encode("utf-8"),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    def refund(self, payment: Payment, amount: Decimal, reason: str) -> Dict[str, Any]:
        raw = {}
        try:
            raw = json.loads(payment.raw_payload or "{}")
        except json.JSONDecodeError:
            raw = {}
        rzp_payment_id = raw.get("razorpay_payment_id") or payment.provider_payment_id
        amount_paise = int((amount * Decimal("100")).quantize(Decimal("1")))
        try:
            resp = httpx.post(
                f"{self.base_url}/payments/{rzp_payment_id}/refund",
                auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
                json={"amount": amount_paise, "notes": {"reason": reason[:200]}},
                timeout=15.0,
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Razorpay refund failed: {exc}",
            ) from exc

        return {
            "provider_refund_id": data.get("id", f"rzp_ref_{uuid.uuid4().hex[:12]}"),
            "status": "succeeded",
            "amount": float(amount),
            "reason": reason,
        }


def get_payment_provider() -> PaymentProvider:
    if (
        settings.PAYMENT_PROVIDER == "razorpay"
        and settings.RAZORPAY_KEY_ID
        and settings.RAZORPAY_KEY_SECRET
    ):
        return RazorpayPaymentProvider()
    return MockSandboxPaymentProvider()


class PaymentService:
    @staticmethod
    def initiate_checkout(
        db: Session,
        order: Order,
        buyer_id: str,
        shipping_address: str,
        idempotency_key: Optional[str] = None,
    ) -> Payment:
        if order.buyer_id != buyer_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the winning buyer can pay for this order")

        if order.status != OrderStatus.PENDING_PAYMENT.value:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Order cannot be paid in status '{order.status}'")

        now = datetime.now(timezone.utc)
        deadline = order.payment_deadline.replace(tzinfo=timezone.utc) if order.payment_deadline.tzinfo is None else order.payment_deadline
        if now > deadline:
            order.status = OrderStatus.EXPIRED.value
            db.commit()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payment deadline has expired")

        if idempotency_key:
            existing = db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
            if existing:
                return existing

        order.shipping_address = shipping_address.strip()
        provider = get_payment_provider()
        res = provider.create_checkout(order, idempotency_key)

        payment = Payment(
            order_id=order.id,
            provider=res["provider"],
            provider_payment_id=res["provider_payment_id"],
            amount=order.amount,
            currency=order.currency,
            status=PaymentStatus.PENDING.value,
            idempotency_key=idempotency_key,
            raw_payload=json.dumps(
                {
                    "sandbox": res.get("is_sandbox", False),
                    "razorpay_order_id": res.get("razorpay_order_id"),
                    "razorpay_key_id": res.get("razorpay_key_id"),
                    "created_at": now.isoformat(),
                }
            ),
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)
        return payment

    @staticmethod
    def verify_razorpay_checkout(
        db: Session,
        order: Order,
        buyer_id: str,
        razorpay_order_id: str,
        razorpay_payment_id: str,
        razorpay_signature: str,
    ) -> Order:
        if order.buyer_id != buyer_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the winning buyer can verify this payment")

        payment = db.scalar(
            select(Payment).where(
                Payment.order_id == order.id,
                Payment.provider_payment_id == razorpay_order_id,
            )
        )
        if not payment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Razorpay payment record not found")

        if payment.status == PaymentStatus.SUCCEEDED.value:
            return order

        provider = RazorpayPaymentProvider()
        if not provider.verify_checkout_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Razorpay payment signature")

        raw = {}
        try:
            raw = json.loads(payment.raw_payload or "{}")
        except json.JSONDecodeError:
            raw = {}
        raw["razorpay_payment_id"] = razorpay_payment_id
        raw["razorpay_signature"] = razorpay_signature
        payment.raw_payload = json.dumps(raw)
        payment.status = PaymentStatus.SUCCEEDED.value

        order.status = OrderStatus.PAID.value
        order.paid_at = datetime.now(timezone.utc)

        NotificationService.create(
            db=db,
            user_id=order.buyer_id,
            notif_type="payment_succeeded",
            title="Payment confirmed",
            message=f"Your Razorpay payment of ₹{order.amount:.2f} for order #{order.id[:8]} was confirmed.",
            link="/orders",
        )
        NotificationService.create(
            db=db,
            user_id=order.seller_id,
            notif_type="order_paid",
            title="Order paid — ready to ship",
            message=f"Buyer completed Razorpay payment for order #{order.id[:8]}. Please prepare shipment.",
            link="/seller",
        )
        db.commit()
        db.refresh(order)
        return order

    @staticmethod
    def process_webhook_event(
        db: Session,
        provider_payment_id: str,
        order_id: str,
        event_status: str,
        amount: Decimal,
    ) -> Order:
        payment = db.scalar(select(Payment).where(Payment.provider_payment_id == provider_payment_id))
        order = db.get(Order, order_id)
        if not payment or not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment or order not found")

        # Idempotent webhook handling: if already succeeded/failed matching status, return early
        if payment.status == event_status:
            return order

        if event_status == PaymentStatus.SUCCEEDED.value:
            if amount != order.amount:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payment amount mismatch")
            payment.status = PaymentStatus.SUCCEEDED.value
            order.status = OrderStatus.PAID.value
            order.paid_at = datetime.now(timezone.utc)
            NotificationService.create(
                db=db,
                user_id=order.buyer_id,
                notif_type="payment_succeeded",
                title="Payment confirmed",
                message=f"Your sandbox payment of ₹{order.amount:.2f} for order #{order.id[:8]} was confirmed.",
                link="/orders",
            )
            NotificationService.create(
                db=db,
                user_id=order.seller_id,
                notif_type="order_paid",
                title="Order paid — ready to ship",
                message=f"Buyer completed payment for order #{order.id[:8]}. Please prepare shipment.",
                link="/seller",
            )
        elif event_status == PaymentStatus.FAILED.value:
            payment.status = PaymentStatus.FAILED.value
            NotificationService.create(
                db=db,
                user_id=order.buyer_id,
                notif_type="payment_failed",
                title="Payment failed",
                message=f"Payment attempt for order #{order.id[:8]} failed. Please retry before the deadline.",
                link="/orders",
            )

        db.commit()
        db.refresh(order)
        return order

    @staticmethod
    def issue_refund(db: Session, order: Order, reason: str, amount: Optional[Decimal] = None) -> Refund:
        payment = db.scalar(
            select(Payment).where(Payment.order_id == order.id, Payment.status == PaymentStatus.SUCCEEDED.value)
        )
        if not payment:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No succeeded payment found for refund")

        refund_amount = amount or payment.amount
        if refund_amount > payment.amount:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Refund exceeds payment amount")

        provider = get_payment_provider()
        res = provider.refund(payment, refund_amount, reason)

        refund = Refund(
            payment_id=payment.id,
            order_id=order.id,
            amount=refund_amount,
            reason=reason,
            status=res["status"],
            provider_refund_id=res["provider_refund_id"],
        )
        payment.status = PaymentStatus.REFUNDED.value
        order.status = OrderStatus.REFUNDED.value
        db.add(refund)
        db.commit()
        db.refresh(refund)
        return refund
