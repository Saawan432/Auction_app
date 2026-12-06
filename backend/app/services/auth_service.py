from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.redis_client import cache_client
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_secure_token,
    get_password_hash,
    hash_token,
    verify_password,
)
from app.models.user import User, UserRole, UserSession, UserStatus, VerificationToken
from app.schemas.auth import (
    TokenPairResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.email_service import email_service


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class AuthService:
    @staticmethod
    def register(db: Session, payload: UserRegisterRequest) -> Tuple[User, str]:
        existing_email = db.scalar(select(User).where(User.email == payload.email.lower()))
        if existing_email:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

        existing_username = db.scalar(select(User).where(User.username == payload.username.lower()))
        if existing_username:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username is already taken")

        user = User(
            email=payload.email.lower(),
            username=payload.username.lower(),
            hashed_password=get_password_hash(payload.password),
            full_name=payload.full_name.strip(),
            role=payload.role if payload.role in (UserRole.BUYER.value, UserRole.SELLER.value) else UserRole.BUYER.value,
            status=UserStatus.ACTIVE.value,
            email_verified=False,
            location=payload.location.strip(),
            avatar_url=f"https://api.dicebear.com/7.x/initials/svg?seed={payload.username.lower()}",
        )
        db.add(user)
        db.flush()

        raw_token = generate_secure_token(24)
        vtoken = VerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            purpose="email_verify",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        db.add(vtoken)
        db.commit()
        db.refresh(user)

        verify_url = f"{settings.FRONTEND_URL}/verify-email?token={raw_token}"
        email_service.send_email(
            to=user.email,
            subject="Verify your Aurelia Auctions account",
            body=f"Welcome {user.full_name}! Verify your email at: {verify_url} (token: {raw_token})",
            token_preview=raw_token,
        )
        return user, raw_token

    @staticmethod
    def login(
        db: Session,
        payload: UserLoginRequest,
        user_agent: str = "",
        ip_address: str = "",
    ) -> TokenPairResponse:
        email = payload.email.lower()
        rate_key = f"login_attempts:{email}:{ip_address}"
        attempts = cache_client.incr_rate_limit(rate_key, settings.RATE_LIMIT_LOGIN_WINDOW_SECONDS)
        if attempts > settings.RATE_LIMIT_LOGIN_ATTEMPTS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Please try again later.",
            )

        user = db.scalar(select(User).where(User.email == email))
        if not user or not verify_password(payload.password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

        if user.status == UserStatus.SUSPENDED.value:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is suspended")

        cache_client.reset_rate_limit(rate_key)

        session_id = str(uuid.uuid4())
        refresh_token = create_refresh_token(subject=user.id, session_id=session_id)
        session = UserSession(
            id=session_id,
            user_id=user.id,
            refresh_token_hash=hash_token(refresh_token),
            user_agent=user_agent[:255],
            ip_address=ip_address[:64],
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
        db.add(session)
        db.commit()

        access_token = create_access_token(subject=user.id, role=user.role)
        return TokenPairResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user),
        )

    @staticmethod
    def refresh(db: Session, refresh_token: str) -> TokenPairResponse:
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

        user_id = payload.get("sub")
        session_id = payload.get("jti")
        session = db.scalar(select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user_id))
        if not session or session.revoked or _ensure_utc(session.expires_at) < datetime.now(timezone.utc):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or revoked")

        if session.refresh_token_hash != hash_token(refresh_token):
            session.revoked = True
            db.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token reuse detected")

        user = db.get(User, user_id)
        if not user or user.status == UserStatus.SUSPENDED.value:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User unavailable")

        # Rotate refresh token
        new_refresh = create_refresh_token(subject=user.id, session_id=session.id)
        session.refresh_token_hash = hash_token(new_refresh)
        session.expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        db.commit()

        access_token = create_access_token(subject=user.id, role=user.role)
        return TokenPairResponse(
            access_token=access_token,
            refresh_token=new_refresh,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user),
        )

    @staticmethod
    def logout(db: Session, user_id: str, refresh_token: Optional[str] = None) -> None:
        if refresh_token:
            payload = decode_token(refresh_token)
            if payload and payload.get("jti"):
                session = db.get(UserSession, payload["jti"])
                if session and session.user_id == user_id:
                    session.revoked = True
                    db.commit()
                    return
        # Revoke all active sessions for user if no specific token provided
        sessions = db.scalars(select(UserSession).where(UserSession.user_id == user_id, UserSession.revoked == False)).all()
        for s in sessions:
            s.revoked = True
        db.commit()

    @staticmethod
    def verify_email(db: Session, raw_token: str) -> User:
        token_hash = hash_token(raw_token)
        record = db.scalar(
            select(VerificationToken).where(
                VerificationToken.token_hash == token_hash,
                VerificationToken.purpose == "email_verify",
                VerificationToken.used == False,
            )
        )
        if not record or _ensure_utc(record.expires_at) < datetime.now(timezone.utc):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification token")

        user = db.get(User, record.user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        record.used = True
        user.email_verified = True
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def request_password_reset(db: Session, email: str) -> Optional[str]:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if not user:
            return None
        raw_token = generate_secure_token(24)
        record = VerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            purpose="password_reset",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        )
        db.add(record)
        db.commit()
        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={raw_token}"
        email_service.send_email(
            to=user.email,
            subject="Reset your Aurelia Auctions password",
            body=f"Reset your password at: {reset_url} (token: {raw_token})",
            token_preview=raw_token,
        )
        return raw_token

    @staticmethod
    def confirm_password_reset(db: Session, raw_token: str, new_password: str) -> None:
        token_hash = hash_token(raw_token)
        record = db.scalar(
            select(VerificationToken).where(
                VerificationToken.token_hash == token_hash,
                VerificationToken.purpose == "password_reset",
                VerificationToken.used == False,
            )
        )
        if not record or _ensure_utc(record.expires_at) < datetime.now(timezone.utc):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")

        user = db.get(User, record.user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        user.hashed_password = get_password_hash(new_password)
        record.used = True
        # Revoke all existing sessions on password reset
        sessions = db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked == False)).all()
        for s in sessions:
            s.revoked = True
        db.commit()
