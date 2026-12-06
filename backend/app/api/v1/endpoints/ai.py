from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.service import AIService
from app.api.deps import get_optional_user, require_roles
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.governance import (
    AIListingAssistRequest,
    AIListingAssistResponse,
    AIPriceEstimateRequest,
    AIPriceEstimateResponse,
    AISearchRequest,
    AISearchResponse,
)
from app.utils.serializers import serialize_auction_summary

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


@router.post("/listing-assist", response_model=AIListingAssistResponse)
def ai_listing_assist(
    payload: AIListingAssistRequest,
    current_user: User = Depends(require_roles(UserRole.SELLER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    res = AIService.assist_listing(
        db=db,
        user_id=current_user.id,
        notes=payload.notes,
        condition=payload.condition,
        image_urls=payload.image_urls,
    )
    return AIListingAssistResponse(**res)


@router.post("/search", response_model=AISearchResponse)
def ai_search_auctions(
    payload: AISearchRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    res = AIService.search_auctions(
        db=db,
        user_id=current_user.id if current_user else None,
        query=payload.query,
    )
    serialized = [serialize_auction_summary(db, a, current_user_id=current_user.id if current_user else None) for a in res["auctions"]]
    return AISearchResponse(
        interpreted_filters=res["interpreted_filters"],
        explanation=res["explanation"],
        provider=res["provider"],
        model=res["model"],
        results=serialized,
    )


@router.post("/price-estimate", response_model=AIPriceEstimateResponse)
def ai_price_estimate(
    payload: AIPriceEstimateRequest,
    current_user: User = Depends(require_roles(UserRole.SELLER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    res = AIService.estimate_price(
        db=db,
        user_id=current_user.id,
        title=payload.title,
        category_slug=payload.category_slug,
        condition=payload.condition,
    )
    return AIPriceEstimateResponse(**res)
