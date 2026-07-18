"""
Retriever — fetches circuit payload + chat history for RAG context assembly.
"""

from __future__ import annotations

from app.db.repositories.chat_repo import get_history
from app.db.repositories.circuit_repo import CircuitRepository
from app.schemas.chat import ChatMessage
from app.schemas.circuit_payload import CircuitPayload


async def retrieve_context(
    circuit_id: str,
    repo: CircuitRepository,
) -> tuple[CircuitPayload, list[ChatMessage]]:
    """Return (payload, chat_history) for the given circuit."""
    payload = await repo.get(circuit_id)
    history = await get_history(circuit_id)
    return payload, history
