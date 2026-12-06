from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.auction import Auction, AuctionStatus, Listing, ListingStatus
from app.models.governance import AuditLog, Report, RiskSignal
from app.models.order import Order, OrderStatus
from app.models.user import User, UserRole
from app.schemas.auction import AuctionSummaryResponse
from app.schemas.auth import AdminUserUpdateRequest, UserResponse
from app.schemas.governance import (
    AdminStatsResponse,
    AuditLogResponse,
    ModerationActionRequest,
    ReportResolveRequest,
    ReportResponse,
    RiskSignalResponse,
    RiskSignalReviewRequest,
)
from app.schemas.order import OrderResponse
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService
from app.utils.serializers import serialize_auction_summary

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get("/stats", response_model=AdminStatsResponse)
def get_admin_stats(
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    return AdminStatsResponse(
        total_users=db.scalar(select(func.count(User.id))) or 0,
        total_sellers=db.scalar(select(func.count(User.id)).where(User.role == UserRole.SELLER.value)) or 0,
        live_auctions=db.scalar(select(func.count(Auction.id)).where(Auction.status == AuctionStatus.LIVE.value)) or 0,
        scheduled_auctions=db.scalar(select(func.count(Auction.id)).where(Auction.status == AuctionStatus.SCHEDULED.value)) or 0,
        ended_auctions=db.scalar(
            select(func.count(Auction.id)).where(Auction.status.in_([AuctionStatus.SOLD.value, AuctionStatus.UNSOLD.value, AuctionStatus.ENDED.value]))
        )
        or 0,
        pending_moderation=db.scalar(select(func.count(Listing.id)).where(Listing.status == ListingStatus.PENDING_REVIEW.value)) or 0,
        open_reports=db.scalar(select(func.count(Report.id)).where(Report.status.in_(["open", "investigating"]))) or 0,
        flagged_risk_signals=db.scalar(select(func.count(RiskSignal.id)).where(RiskSignal.status == "flagged")) or 0,
        total_orders=db.scalar(select(func.count(Order.id))) or 0,
        gmv_total=float(
            db.scalar(select(func.coalesce(func.sum(Order.amount), 0)).where(Order.status != OrderStatus.CANCELLED.value)) or 0
        ),
    )


@router.get("/users", response_model=List[UserResponse])
def list_users(
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    users = db.scalars(select(User).order_by(User.created_at.desc()).limit(100)).all()
    return [UserResponse.model_validate(u) for u in users]


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user_admin(
    user_id: str,
    payload: AdminUserUpdateRequest,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    changes = {}
    if payload.role is not None:
        changes["role"] = (user.role, payload.role)
        user.role = payload.role
    if payload.status is not None:
        changes["status"] = (user.status, payload.status)
        user.status = payload.status
    if payload.email_verified is not None:
        changes["email_verified"] = (user.email_verified, payload.email_verified)
        user.email_verified = payload.email_verified

    AuditService.log(
        db=db,
        actor_id=admin.id,
        action="admin.user.update",
        target_type="user",
        target_id=user.id,
        metadata=changes,
        ip_address=request.client.host if request.client else "",
    )
    db.commit()
    db.refresh(user)
    return UserResponse.model_validate(user)


@router.get("/moderation", response_model=List[AuctionSummaryResponse])
def list_pending_moderation(
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    auctions = db.scalars(
        select(Auction)
        .join(Listing, Auction.listing_id == Listing.id)
        .options(
            selectinload(Auction.listing).selectinload(Listing.images),
            selectinload(Auction.listing).selectinload(Listing.category),
            selectinload(Auction.listing).selectinload(Listing.seller),
        )
        .where(Listing.status == ListingStatus.PENDING_REVIEW.value)
        .order_by(Listing.created_at.asc())
    ).all()
    return [serialize_auction_summary(db, a) for a in auctions]


@router.post("/moderation/{listing_id}")
def moderate_listing(
    listing_id: str,
    payload: ModerationActionRequest,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    listing = db.get(Listing, listing_id)
    if not listing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Listing not found")

    listing.status = payload.decision
    listing.moderation_notes = payload.notes.strip()

    auction = db.scalar(select(Auction).where(Auction.listing_id == listing.id))
    now = datetime.now(timezone.utc)
    if payload.decision == ListingStatus.APPROVED.value and auction:
        starts = auction.starts_at.replace(tzinfo=timezone.utc) if auction.starts_at.tzinfo is None else auction.starts_at
        ends = auction.ends_at.replace(tzinfo=timezone.utc) if auction.ends_at.tzinfo is None else auction.ends_at
        if starts <= now < ends:
            auction.status = AuctionStatus.LIVE.value

    NotificationService.notify_listing_moderation(db, listing.seller_id, listing.title, payload.decision, payload.notes)
    AuditService.log(
        db=db,
        actor_id=admin.id,
        action=f"admin.listing.{payload.decision}",
        target_type="listing",
        target_id=listing.id,
        metadata={"notes": payload.notes},
        ip_address=request.client.host if request.client else "",
    )
    db.commit()
    return {"listing_id": listing.id, "status": listing.status}


@router.post("/auctions/{auction_id}/cancel")
def cancel_auction(
    auction_id: str,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    auction = db.get(Auction, auction_id)
    if not auction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Auction not found")
    auction.status = AuctionStatus.CANCELLED.value
    AuditService.log(
        db=db,
        actor_id=admin.id,
        action="admin.auction.cancel",
        target_type="auction",
        target_id=auction.id,
        ip_address=request.client.host if request.client else "",
    )
    db.commit()
    return {"auction_id": auction.id, "status": auction.status}


@router.get("/reports", response_model=List[ReportResponse])
def list_reports(
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    reports = db.scalars(select(Report).order_by(Report.created_at.desc()).limit(100)).all()
    return [ReportResponse.model_validate(r) for r in reports]


@router.patch("/reports/{report_id}", response_model=ReportResponse)
def resolve_report(
    report_id: str,
    payload: ReportResolveRequest,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    report.status = payload.status
    report.resolution_notes = payload.resolution_notes.strip()
    report.resolved_by = admin.id
    AuditService.log(
        db=db,
        actor_id=admin.id,
        action="admin.report.resolve",
        target_type="report",
        target_id=report.id,
        metadata={"status": payload.status},
        ip_address=request.client.host if request.client else "",
    )
    db.commit()
    db.refresh(report)
    return ReportResponse.model_validate(report)


@router.get("/risk-signals", response_model=List[RiskSignalResponse])
def list_risk_signals(
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    signals = db.scalars(select(RiskSignal).order_by(RiskSignal.created_at.desc()).limit(100)).all()
    return [RiskSignalResponse.model_validate(s) for s in signals]


@router.patch("/risk-signals/{signal_id}", response_model=RiskSignalResponse)
def review_risk_signal(
    signal_id: str,
    payload: RiskSignalReviewRequest,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    signal = db.get(RiskSignal, signal_id)
    if not signal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Risk signal not found")
    signal.status = payload.status
    signal.reviewed_by = admin.id
    AuditService.log(
        db=db,
        actor_id=admin.id,
        action="admin.risk_signal.review",
        target_type="risk_signal",
        target_id=signal.id,
        metadata={"status": payload.status},
        ip_address=request.client.host if request.client else "",
    )
    db.commit()
    db.refresh(signal)
    return RiskSignalResponse.model_validate(signal)


@router.get("/orders", response_model=List[OrderResponse])
def list_all_orders(
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    orders = db.scalars(select(Order).options(selectinload(Order.payments)).order_by(Order.created_at.desc()).limit(100)).all()
    return [OrderResponse.model_validate(o) for o in orders]


@router.get("/audit-logs", response_model=List[AuditLogResponse])
def list_audit_logs(
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    logs = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100)).all()
    return [AuditLogResponse.model_validate(l) for l in logs]
