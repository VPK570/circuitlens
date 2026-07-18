"""FastAPI application entry point."""

from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.config import get_settings
from app.core.logging import setup_logging
from app.core.security import verify_api_key
from app.db.redis_client import close_redis, init_redis

settings = get_settings()

app = FastAPI(
    title="CircuitLens API",
    description="Breadboard photo → SPICE netlist + LLM chatbot.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, dependencies=[Depends(verify_api_key)])


@app.on_event("startup")
async def startup() -> None:
    setup_logging(settings.log_level)
    await init_redis()


@app.on_event("shutdown")
async def shutdown() -> None:
    await close_redis()
