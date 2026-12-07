from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.logging import setup_logging
from app.core.redis_client import cache_client
from app.core.security import decode_token
from app.services.bidding_engine import BiddingEngine
from app.tasks.reconciler import run_auction_reconciler
from app.utils.seed import seed_database
from app.websocket.manager import ws_manager

setup_logging(debug=settings.DEBUG)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure tables exist in local dev mode and seed demo data if empty
    Base.metadata.create_all(bind=engine)
    if settings.ENVIRONMENT != "test":
        db = SessionLocal()
        try:
            seed_database(db, force_if_empty=True)
            BiddingEngine.reconcile_auctions(db)
        finally:
            db.close()

    reconciler_task = asyncio.create_task(run_auction_reconciler(interval_seconds=15))
    try:
        yield
    finally:
        reconciler_task.cancel()
        try:
            await reconciler_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_origin_regex=settings.BACKEND_CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

upload_path = Path(settings.UPLOAD_DIR)
upload_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["Health"])
def health_check():
    db_ok = False
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db_ok = True
        db.close()
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "environment": settings.ENVIRONMENT,
        "database": "connected" if db_ok else "error",
        "redis": "connected" if cache_client.is_redis_connected else "in_memory_fallback",
        "ai_provider": settings.AI_PROVIDER,
        "payment_provider": settings.PAYMENT_PROVIDER,
        "server_time": datetime.now(timezone.utc).isoformat(),
    }


@app.websocket(f"{settings.API_V1_PREFIX}/ws/auctions/{{auction_id}}")
async def auction_websocket(websocket: WebSocket, auction_id: str):
    await ws_manager.connect(auction_id, websocket)
    try:
        await websocket.send_json(
            {
                "type": "connected",
                "auction_id": auction_id,
                "server_time": datetime.now(timezone.utc).isoformat(),
            }
        )
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong", "server_time": datetime.now(timezone.utc).isoformat()})
    except WebSocketDisconnect:
        await ws_manager.disconnect(auction_id, websocket)
    except Exception:
        await ws_manager.disconnect(auction_id, websocket)


@app.websocket(f"{settings.API_V1_PREFIX}/ws/marketplace")
async def marketplace_websocket(websocket: WebSocket):
    room_key = "__marketplace__"
    await ws_manager.connect(room_key, websocket)
    try:
        await websocket.send_json(
            {
                "type": "connected",
                "channel": "marketplace",
                "server_time": datetime.now(timezone.utc).isoformat(),
            }
        )
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong", "server_time": datetime.now(timezone.utc).isoformat()})
    except WebSocketDisconnect:
        await ws_manager.disconnect(room_key, websocket)
    except Exception:
        await ws_manager.disconnect(room_key, websocket)


@app.websocket(f"{settings.API_V1_PREFIX}/ws/notifications")
async def notifications_websocket(websocket: WebSocket):
    token = websocket.query_params.get("token", "")
    payload = decode_token(token) if token else None
    if not payload or payload.get("type") != "access" or not payload.get("sub"):
        await websocket.close(code=4001)
        return

    user_id = str(payload["sub"])
    room_key = f"__user__:{user_id}"
    await ws_manager.connect(room_key, websocket)
    try:
        await websocket.send_json(
            {
                "type": "connected",
                "channel": "notifications",
                "user_id": user_id,
                "server_time": datetime.now(timezone.utc).isoformat(),
            }
        )
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong", "server_time": datetime.now(timezone.utc).isoformat()})
    except WebSocketDisconnect:
        await ws_manager.disconnect(room_key, websocket)
    except Exception:
        await ws_manager.disconnect(room_key, websocket)
