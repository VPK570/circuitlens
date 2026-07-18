"""
Redis client wrapper — chat/session cache + Celery broker.

Provides a single async Redis connection. Tests inject fakeredis instead.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import redis.asyncio as aioredis

from app.config import get_settings
from app.core.exceptions import DatabaseError

logger = logging.getLogger(__name__)

_redis_client: aioredis.Redis | None = None


def get_redis() -> aioredis.Redis:
    """Return the shared Redis client. Call init_redis() at startup first."""
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_client


async def init_redis() -> None:
    """Call in FastAPI startup handler."""
    client = get_redis()
    try:
        await client.ping()
        logger.info("Redis connected.")
    except Exception as exc:
        raise DatabaseError(f"Redis connection failed: {exc}") from exc


async def close_redis() -> None:
    """Call in FastAPI shutdown handler."""
    global _redis_client
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None


# ---------------------------------------------------------------------------
# Typed helpers
# ---------------------------------------------------------------------------

async def redis_set_json(key: str, value: Any, ttl_seconds: int | None = None) -> None:
    client = get_redis()
    serialized = json.dumps(value)
    try:
        if ttl_seconds:
            await client.setex(key, ttl_seconds, serialized)
        else:
            await client.set(key, serialized)
    except Exception as exc:
        raise DatabaseError(f"Redis SET failed for key '{key}': {exc}") from exc


async def redis_get_json(key: str) -> Any | None:
    client = get_redis()
    try:
        raw = await client.get(key)
    except Exception as exc:
        raise DatabaseError(f"Redis GET failed for key '{key}': {exc}") from exc
    return json.loads(raw) if raw else None


async def redis_delete(key: str) -> None:
    client = get_redis()
    try:
        await client.delete(key)
    except Exception as exc:
        raise DatabaseError(f"Redis DELETE failed for key '{key}': {exc}") from exc
