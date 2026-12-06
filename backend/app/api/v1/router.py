from fastapi import APIRouter

from app.api.v1.endpoints import admin, ai, auctions, auth, notifications, orders, seller

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(auctions.router)
api_router.include_router(seller.router)
api_router.include_router(orders.router)
api_router.include_router(notifications.router)
api_router.include_router(ai.router)
api_router.include_router(admin.router)
