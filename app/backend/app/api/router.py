"""Top-level API router — mounts all versioned sub-routers."""

from fastapi import APIRouter

from app.api.v1 import circuits, chat, health, simulate

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(circuits.router)
api_router.include_router(chat.router)
api_router.include_router(simulate.router)
