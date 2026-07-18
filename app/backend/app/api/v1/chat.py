"""Chat endpoint — POST /circuits/{id}/chat."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.chatbot.rag_pipeline import run_chat
from app.core.exceptions import CircuitNotFoundError, DatabaseError
from app.db.repositories.chat_repo import clear_history, get_history
from app.dependencies import CircuitRepoDep
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/circuits", tags=["chat"])


@router.post("/{circuit_id}/chat", response_model=ChatResponse)
async def chat(
    circuit_id: str,
    body: ChatRequest,
    repo: CircuitRepoDep,
) -> ChatResponse:
    try:
        reply = await run_chat(circuit_id, body.message, repo)
        history = await get_history(circuit_id)
    except CircuitNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except DatabaseError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    return ChatResponse(circuit_id=circuit_id, reply=reply, history=history)


@router.delete("/{circuit_id}/chat/history", status_code=status.HTTP_204_NO_CONTENT)
async def clear_chat_history(circuit_id: str, repo: CircuitRepoDep) -> None:
    """Wipe chat history for a circuit (useful for testing / fresh sessions)."""
    try:
        await repo.get(circuit_id)
        await clear_history(circuit_id)
    except CircuitNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
