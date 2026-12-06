from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CheckoutRequest(BaseModel):
    shipping_address: str = Field(min_length=5, max_length=500)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class OrderFulfillmentUpdateRequest(BaseModel):
    status: str = Field(pattern=r"^(processing|shipped|delivered)$")
    tracking_number: Optional[str] = Field(default=None, max_length=128)


class RefundRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    amount: Optional[Decimal] = Field(default=None, gt=0)


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    order_id: str
    provider: str
    provider_payment_id: Optional[str] = None
    razorpay_order_id: Optional[str] = None
    razorpay_key_id: Optional[str] = None
    amount: Decimal
    currency: str
    status: str
    created_at: datetime


class RazorpayVerifyRequest(BaseModel):
    razorpay_order_id: str = Field(min_length=3, max_length=128)
    razorpay_payment_id: str = Field(min_length=3, max_length=128)
    razorpay_signature: str = Field(min_length=8, max_length=256)


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    auction_id: str
    buyer_id: str
    seller_id: str
    amount: Decimal
    currency: str
    status: str
    shipping_address: str
    tracking_number: str
    payment_deadline: datetime
    paid_at: Optional[datetime] = None
    created_at: datetime
    payments: List[PaymentResponse] = []
    auction_title: Optional[str] = None
    is_sandbox_payment: bool = True


class WebhookEventRequest(BaseModel):
    event_id: str
    provider_payment_id: str
    order_id: str
    status: str = Field(pattern=r"^(succeeded|failed)$")
    amount: Decimal
