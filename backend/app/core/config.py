from __future__ import annotations

import json
import os
from typing import Annotated, List, Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=os.getenv("ENV_FILE", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Aurelia Auction Marketplace"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_CORS_ORIGINS: Annotated[List[str], NoDecode] = [
        "http://localhost:5173",
        "http://localhost:8100",
        "capacitor://localhost",
        "http://localhost",
        "https://localhost",
    ]
    BACKEND_CORS_ORIGIN_REGEX: Optional[str] = r"^https://.*\.vercel\.app$"

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v):
        if isinstance(v, str):
            stripped = v.strip()
            if stripped.startswith("["):
                return json.loads(stripped)
            return [i.strip() for i in stripped.split(",") if i.strip()]
        return v

    # Database (PostgreSQL in Docker/Prod, SQLite fallback if explicitly configured for local zero-infra dev)
    DATABASE_URL: str = "sqlite:///./auction_dev.db"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v):
        if isinstance(v, str):
            if v.startswith("postgres://"):
                return v.replace("postgres://", "postgresql+psycopg://", 1)
            if v.startswith("postgresql://"):
                return v.replace("postgresql://", "postgresql+psycopg://", 1)
        return v

    # Redis
    REDIS_URL: Optional[str] = None

    # Security & JWT
    SECRET_KEY: str = "dev-insecure-secret-key-change-in-production-0123456789abcdef"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    RATE_LIMIT_LOGIN_ATTEMPTS: int = 5
    RATE_LIMIT_LOGIN_WINDOW_SECONDS: int = 300

    # Auction Engine
    DEFAULT_ANTI_SNIPE_WINDOW_SECONDS: int = 120
    DEFAULT_ANTI_SNIPE_EXTENSION_SECONDS: int = 120
    DEFAULT_MIN_BID_INCREMENT: float = 50.00
    DEFAULT_PAYMENT_DEADLINE_HOURS: int = 48
    MODERATION_REQUIRED_BEFORE_PUBLISH: bool = False

    # Email Adapter
    EMAIL_PROVIDER: str = "local_console"
    EMAIL_FROM: str = "no-reply@aurelia-auctions.local"
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None

    # Payment Provider
    PAYMENT_PROVIDER: str = "mock_sandbox"
    PAYMENT_WEBHOOK_SECRET: str = "whsec_mock_secret_replace_in_prod"
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""
    ENABLE_BID_DEPOSITS: bool = False
    ENABLE_ESCROW: bool = False
    ENABLE_AUTO_CHARGING: bool = False
    ENABLE_PAYOUTS: bool = False

    # AI Service Layer
    AI_PROVIDER: str = "mock"
    AI_MODEL: str = "mock-auction-v1"
    AI_API_KEY: Optional[str] = None
    AI_MAX_REQUESTS_PER_USER_PER_HOUR: int = 30

    # Storage
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 10


settings = Settings()
