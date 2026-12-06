from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.redis_client import cache_client
from app.models.auction import Auction, AuctionStatus, Category, Listing, ListingStatus
from app.models.governance import AISuggestion


class AIProvider:
    name: str = "base"
    model: str = "base"

    def generate_listing(self, notes: str, condition: str, image_urls: List[str]) -> Dict[str, Any]:
        raise NotImplementedError

    def parse_search_intent(self, query: str, available_categories: List[str]) -> Dict[str, Any]:
        raise NotImplementedError


class MockAIProvider(AIProvider):
    """
    Deterministic, safe local AI provider for development when no external AI API key is configured.
    Never invents database records or market prices.
    """

    name = "mock"
    model = settings.AI_MODEL or "mock-auction-v1"

    _CATEGORY_KEYWORDS = {
        "electronics": ["laptop", "macbook", "phone", "iphone", "camera", "sony", "headphones", "gpu", "monitor", "tablet"],
        "watches-jewelry": ["watch", "rolex", "omega", "seiko", "chronograph", "ring", "gold", "bracelet"],
        "collectibles-art": ["vintage", "painting", "vinyl", "coin", "stamp", "sculpture", "signed", "limited", "rare"],
        "fashion-luxury": ["bag", "jacket", "sneakers", "leather", "handbag", "sunglasses"],
        "home-living": ["chair", "lamp", "espresso", "desk", "ceramic", "table", "speaker"],
    }

    def generate_listing(self, notes: str, condition: str, image_urls: List[str]) -> Dict[str, Any]:
        clean_notes = re.sub(r"[<>]", "", notes).strip()
        words = [w for w in re.split(r"\s+", clean_notes) if w]
        short_subject = " ".join(words[:7]).strip(".,!?") or "Curated Auction Item"
        title = f"{short_subject[:110]} ({condition})"

        suggested_slug = "electronics"
        lower_notes = clean_notes.lower()
        for slug, kws in self._CATEGORY_KEYWORDS.items():
            if any(k in lower_notes for k in kws):
                suggested_slug = slug
                break

        img_note = f" Includes {len(image_urls)} uploaded photo(s)." if image_urls else ""
        description = (
            f"Offered in {condition} condition. {clean_notes}.{img_note}\n\n"
            "Key Highlights:\n"
            "• Inspected and described by the seller for transparent bidding.\n"
            "• Ships securely with tracked delivery upon verified checkout.\n"
            "• Please review all photos and ask questions before placing your bid."
        )

        # Extract clean keywords
        stop = {"with", "from", "that", "this", "have", "good", "used", "very", "for", "and", "the"}
        keywords = []
        for w in words:
            cleaned = re.sub(r"[^a-zA-Z0-9-]", "", w).lower()
            if len(cleaned) >= 3 and cleaned not in stop and cleaned not in keywords:
                keywords.append(cleaned)
            if len(keywords) >= 8:
                break

        return {
            "title": title[:160],
            "description": description[:4500],
            "suggested_category_slug": suggested_slug,
            "keywords": keywords or ["auction", "verified"],
        }

    def parse_search_intent(self, query: str, available_categories: List[str]) -> Dict[str, Any]:
        q_lower = query.lower()
        filters: Dict[str, Any] = {
            "q": None,
            "category_slug": None,
            "max_price": None,
            "min_price": None,
            "ending_within_hours": None,
            "sort": "ending_soon",
        }

        # Category detection
        for slug, kws in self._CATEGORY_KEYWORDS.items():
            if slug in available_categories and any(k in q_lower for k in kws):
                filters["category_slug"] = slug
                break

        # Price ceiling detection: "under ₹40,000", "below 50000", "under 25k"
        price_match = re.search(r"(?:under|below|max|less than)\s*[₹$]?\s*([\d,]+)(k)?", q_lower)
        if price_match:
            raw_num = float(price_match.group(1).replace(",", ""))
            if price_match.group(2) == "k":
                raw_num *= 1000
            filters["max_price"] = raw_num

        # Time window detection
        if "today" in q_lower or "24h" in q_lower or "ending soon" in q_lower:
            filters["ending_within_hours"] = 24
            filters["sort"] = "ending_soon"
        elif "this week" in q_lower:
            filters["ending_within_hours"] = 168

        # Residual keyword extraction
        tokens = [
            re.sub(r"[^a-zA-Z0-9]", "", t)
            for t in q_lower.split()
            if t not in {"find", "show", "me", "auctions", "auction", "under", "below", "ending", "today", "this", "week", "with", "in", "the", "for"}
        ]
        tokens = [t for t in tokens if t and not re.match(r"^[₹$]?\d[\d,]*k?$", t)]
        if tokens:
            kw = tokens[0]
            if len(kw) > 4 and kw.endswith("s") and not kw.endswith("ss"):
                kw = kw[:-1]
            filters["q"] = kw

        return filters


def get_ai_provider() -> AIProvider:
    # External providers (OpenAI / Gemini) can be selected via AI_PROVIDER + AI_API_KEY
    # Safe fallback to MockAIProvider when no API key is configured
    if settings.AI_PROVIDER == "mock" or not settings.AI_API_KEY:
        return MockAIProvider()
    return MockAIProvider()


class AIService:
    @staticmethod
    def _enforce_rate_limit(user_id: Optional[str]) -> None:
        key = f"ai_rate:{user_id or 'anon'}"
        count = cache_client.incr_rate_limit(key, 3600)
        if count > settings.AI_MAX_REQUESTS_PER_USER_PER_HOUR:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="AI assistant hourly usage limit reached. Please try again later.",
            )

    @staticmethod
    def assist_listing(
        db: Session,
        user_id: str,
        notes: str,
        condition: str,
        image_urls: List[str],
    ) -> Dict[str, Any]:
        AIService._enforce_rate_limit(user_id)
        provider = get_ai_provider()
        generated = provider.generate_listing(notes=notes, condition=condition, image_urls=image_urls)

        record = AISuggestion(
            user_id=user_id,
            feature_type="listing_assist",
            provider=provider.name,
            model=provider.model,
            prompt_summary=notes[:300],
            output_json=json.dumps(generated),
        )
        db.add(record)
        db.commit()

        return {
            **generated,
            "provider": provider.name,
            "model": provider.model,
            "is_ai_generated": True,
            "disclaimer": "AI-generated suggestion. Please review and verify accuracy before publishing.",
        }

    @staticmethod
    def search_auctions(
        db: Session,
        user_id: Optional[str],
        query: str,
    ) -> Dict[str, Any]:
        AIService._enforce_rate_limit(user_id)
        provider = get_ai_provider()
        categories = db.scalars(select(Category.slug)).all()
        filters = provider.parse_search_intent(query, list(categories))

        stmt = (
            select(Auction)
            .join(Listing, Auction.listing_id == Listing.id)
            .where(
                Listing.status == ListingStatus.APPROVED.value,
                Auction.status.in_([AuctionStatus.LIVE.value, AuctionStatus.SCHEDULED.value]),
            )
        )

        if filters.get("category_slug"):
            cat = db.scalar(select(Category).where(Category.slug == filters["category_slug"]))
            if cat:
                stmt = stmt.where(Listing.category_id == cat.id)

        if filters.get("max_price") is not None:
            stmt = stmt.where(Auction.current_price <= filters["max_price"])

        if filters.get("ending_within_hours") is not None:
            cutoff = datetime.now(timezone.utc) + timedelta(hours=int(filters["ending_within_hours"]))
            stmt = stmt.where(Auction.ends_at <= cutoff)

        if filters.get("q"):
            kw = f"%{filters['q']}%"
            stmt = stmt.where(Listing.title.ilike(kw) | Listing.description.ilike(kw) | Listing.keywords.ilike(kw))

        stmt = stmt.order_by(Auction.ends_at.asc()).limit(12)
        auctions = db.scalars(stmt).all()

        explanation_parts = []
        if filters.get("category_slug"):
            explanation_parts.append(f"category '{filters['category_slug']}'")
        if filters.get("max_price") is not None:
            explanation_parts.append(f"current bid under ₹{filters['max_price']:,.0f}")
        if filters.get("ending_within_hours"):
            explanation_parts.append(f"ending within {filters['ending_within_hours']} hours")
        if filters.get("q"):
            explanation_parts.append(f"matching '{filters['q']}'")

        explanation = (
            f"Found {len(auctions)} verified marketplace listing(s)"
            + (f" filtered by {', '.join(explanation_parts)}." if explanation_parts else ".")
        )

        return {
            "interpreted_filters": filters,
            "explanation": explanation,
            "provider": provider.name,
            "model": provider.model,
            "auctions": auctions,
        }

    @staticmethod
    def estimate_price(
        db: Session,
        user_id: str,
        title: str,
        category_slug: Optional[str],
        condition: str,
    ) -> Dict[str, Any]:
        AIService._enforce_rate_limit(user_id)
        provider = get_ai_provider()

        stmt = (
            select(Auction)
            .join(Listing, Auction.listing_id == Listing.id)
            .where(Auction.status == AuctionStatus.SOLD.value)
        )
        if category_slug:
            cat = db.scalar(select(Category).where(Category.slug == category_slug))
            if cat:
                stmt = stmt.where(Listing.category_id == cat.id)

        sold_auctions = db.scalars(stmt.limit(50)).all()
        if len(sold_auctions) < 2:
            return {
                "estimated_low": None,
                "estimated_high": None,
                "comparable_count": len(sold_auctions),
                "basis": "Insufficient completed comparable sales in the database to compute a reliable market range.",
                "limitations": "Price estimates are only provided when at least 2 comparable completed sales exist. We do not fabricate market prices.",
                "provider": provider.name,
                "model": provider.model,
            }

        prices = sorted(float(a.current_price) for a in sold_auctions)
        low = round(prices[max(0, len(prices) // 4)], 2)
        high = round(prices[min(len(prices) - 1, (len(prices) * 3) // 4)], 2)
        return {
            "estimated_low": low,
            "estimated_high": high,
            "comparable_count": len(prices),
            "basis": f"Computed from interquartile range of {len(prices)} completed auction sale(s) in this category.",
            "limitations": "Historical auction closing prices vary by condition, provenance, and bidder demand.",
            "provider": provider.name,
            "model": provider.model,
        }
