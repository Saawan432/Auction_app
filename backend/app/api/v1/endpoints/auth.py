from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import (
    LogoutRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshTokenRequest,
    TokenPairResponse,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRegisterRequest,
    UserResponse,
    VerifyEmailRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    user, _ = AuthService.register(db, payload)
    return UserResponse.model_validate(user)


@router.post("/login", response_model=TokenPairResponse)
def login(payload: UserLoginRequest, request: Request, db: Session = Depends(get_db)):
    ua = request.headers.get("user-agent", "")
    ip = request.client.host if request.client else ""
    return AuthService.login(db, payload, user_agent=ua, ip_address=ip)


@router.post("/refresh", response_model=TokenPairResponse)
def refresh_token(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    return AuthService.refresh(db, payload.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutRequest = LogoutRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    AuthService.logout(db, current_user.id, payload.refresh_token)
    return None


@router.post("/verify-email", response_model=UserResponse)
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = AuthService.verify_email(db, payload.token)
    return UserResponse.model_validate(user)


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    AuthService.request_password_reset(db, payload.email)
    return {"message": "If an account exists for that email, a reset link has been dispatched."}


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirmRequest, db: Session = Depends(get_db)):
    AuthService.confirm_password_reset(db, payload.token, payload.new_password)
    return {"message": "Password has been reset successfully."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    for field in ("full_name", "phone", "bio", "location", "avatar_url"):
        val = getattr(payload, field)
        if val is not None:
            setattr(current_user, field, val.strip() if isinstance(val, str) else val)
    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)
