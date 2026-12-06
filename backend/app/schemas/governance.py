from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    type: str
    title: str
    message: str
    link: str
    is_read: bool
    created_at: datetime


class ReportCreateRequest(BaseModel):
    auction_id: Optional[str] = None
    reported_user_id: Optional[str] = None
    reason: str = Field(min_length=3, max_length=120)
    details: str = Field(default="", max_length=2000)


class ReportResolveRequest(BaseModel):
    status: str = Field(pattern=r"^(investigating|resolved|dismissed)$")
    resolution_notes: str = Field(default="", max_length=2000)


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    reporter_id: str
    auction_id: Optional[str] = None
    reported_user_id: Optional[str] = None
    reason: str
    details: str
    status: str
    resolution_notes: str
    resolved_by: Optional[str] = None
    created_at: datetime


class RiskSignalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    auction_id: str
    user_id: Optional[str] = None
    bid_id: Optional[str] = None
    risk_score: float
    signal_type: str
    explanation: str
    status: str
    created_at: datetime


class RiskSignalReviewRequest(BaseModel):
    status: str = Field(pattern=r"^(reviewed_safe|escalated)$")


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    actor_id: Optional[str] = None
    action: str
    target_type: str
    target_id: str
    metadata_json: str
    ip_address: str
    created_at: datetime


class ModerationActionRequest(BaseModel):
    decision: str = Field(pattern=r"^(approved|rejected)$")
    notes: str = Field(default="", max_length=1000)


class AdminStatsResponse(BaseModel):
    total_users: int
    total_sellers: int
    live_auctions: int
    scheduled_auctions: int
    ended_auctions: int
    pending_moderation: int
    open_reports: int
    flagged_risk_signals: int
    total_orders: int
    gmv_total: float


class AIListingAssistRequest(BaseModel):
    notes: str = Field(min_length=3, max_length=2000)
    condition: str = Field(default="Used - Good", max_length=48)
    image_urls: List[str] = Field(default_factory=list)


class AIListingAssistResponse(BaseModel):
    title: str
    description: str
    suggested_category_slug: str
    keywords: List[str]
    provider: str
    model: str
    is_ai_generated: bool = True
    disclaimer: str = "AI-generated suggestion. Please review and verify accuracy before publishing."


class AISearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=300)


class AISearchResponse(BaseModel):
    interpreted_filters: Dict[str, Any]
    explanation: str
    provider: str
    model: str
    results: List[Any]


class AIPriceEstimateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    category_slug: Optional[str] = None
    condition: str = "Used - Good"


class AIPriceEstimateResponse(BaseModel):
    estimated_low: Optional[float] = None
    estimated_high: Optional[float] = None
    comparable_count: int
    basis: str
    limitations: str
    provider: str
    model: str
