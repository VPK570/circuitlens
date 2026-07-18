"""
Chat history repository — Redis-backed, keyed per circuit.

Key schema: chat:{circuit_id}  →  JSON list of ChatMessage dicts
TTL: settings.redis_chat_ttl_seconds (default 3600)
"""

from __future__ import annotations

from app.config import get_settings
from app.db.redis_client import redis_delete, redis_get_json, redis_set_json
from app.schemas.chat import ChatMessage


def _key(circuit_id: str) -> str:
    return f"chat:{circuit_id}"


async def append_message(circuit_id: str, message: ChatMessage) -> None:
    settings = get_settings()
    key = _key(circuit_id)
    history = await redis_get_json(key) or []
    history.append(message.model_dump(mode="json"))
    await redis_set_json(key, history, ttl_seconds=settings.redis_chat_ttl_seconds)


async def get_history(circuit_id: str) -> list[ChatMessage]:
    raw = await redis_get_json(_key(circuit_id))
    if not raw:
        return []
    return [ChatMessage.model_validate(m) for m in raw]


async def clear_history(circuit_id: str) -> None:
    await redis_delete(_key(circuit_id))
