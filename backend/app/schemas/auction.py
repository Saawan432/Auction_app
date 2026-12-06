from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.auth import PublicSellerResponse


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    description: str
    icon: str


class ListingImageInput(BaseModel):
    url: str = Field(min_length=1, max_length=1000)
    alt_text: str = Field(default="", max_length=200)
    is_primary: bool = False


class ListingImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    url: str
    alt_text: str
    sort_order: int
    is_primary: bool


class ListingCreateRequest(BaseModel):
    title: str = Field(min_length=4, max_length=160)
    description: str = Field(min_length=10, max_length=5000)
    category_id: str
    condition: str = Field(default="Used - Good", max_length=48)
    location: str = Field(default="Mumbai, IN", max_length=120)
    keywords: str = Field(default="", max_length=500)
    images: List[ListingImageInput] = Field(default_factory=list)

    starting_price: Decimal = Field(gt=0)
    reserve_price: Optional[Decimal] = Field(default=None, gt=0)
    min_increment: Decimal = Field(default=Decimal("50.00"), gt=0)
    starts_at: datetime
    ends_at: datetime
    anti_snipe_window_seconds: int = Field(default=120, ge=0, le=600)
    anti_snipe_extension_seconds: int = Field(default=120, ge=0, le=600)
    submit_for_publish: bool = False

    @model_validator(mode="after")
    def validate_constraints(self) -> "ListingCreateRequest":
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be strictly after starts_at")
        if self.reserve_price is not None and self.reserve_price < self.starting_price:
            raise ValueError("reserve_price cannot be less than starting_price")
        return self


class ListingUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=4, max_length=160)
    description: Optional[str] = Field(default=None, min_length=10, max_length=5000)
    category_id: Optional[str] = None
    condition: Optional[str] = Field(default=None, max_length=48)
    location: Optional[str] = Field(default=None, max_length=120)
    keywords: Optional[str] = Field(default=None, max_length=500)
    images: Optional[List[ListingImageInput]] = None
    starting_price: Optional[Decimal] = Field(default=None, gt=0)
    reserve_price: Optional[Decimal] = Field(default=None, gt=0)
    min_increment: Optional[Decimal] = Field(default=None, gt=0)
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None


class BidCreateRequest(BaseModel):
    amount: Decimal = Field(gt=0)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class BidResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    auction_id: str
    bidder_id: str
    bidder_username: Optional[str] = None
    amount: Decimal
    is_winning: bool
    created_at: datetime


class ListingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    seller_id: str
    category_id: str
    title: str
    description: str
    condition: str
    location: str
    keywords: str
    status: str
    moderation_notes: str
    is_demo: bool
    created_at: datetime
    updated_at: datetime
    category: Optional[CategoryResponse] = None
    images: List[ListingImageResponse] = []
    seller: Optional[PublicSellerResponse] = None


class AuctionSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    listing_id: str
    seller_id: str
    starting_price: Decimal
    min_increment: Decimal
    current_price: Decimal
    next_minimum_bid: Decimal
    bid_count: int
    watcher_count: int
    status: str
    starts_at: datetime
    ends_at: datetime
    reserve_met: bool
    has_reserve: bool
    winner_id: Optional[str] = None
    server_time: datetime
    is_watched: bool = False
    listing: ListingResponse


class AuctionDetailResponse(AuctionSummaryResponse):
    anti_snipe_window_seconds: int
    anti_snipe_extension_seconds: int
    bids: List[BidResponse] = []


class AuctionListResponse(BaseModel):
    items: List[AuctionSummaryResponse]
    total: int
    page: int
    page_size: int
    server_time: datetime
