"""
SurrealDB ORM model for persisted chat history.

Redis is the primary store (TTL-based). This model is for
long-term audit storage if needed later.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pydantic import BaseModel, Field
from app.schemas.chat import ChatMessage


class ChatHistoryRecord(BaseModel):
    id: str                          # surreal record id: chat_history:{circuit_id}
    circuit_id: str
    messages: list[ChatMessage] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def new(cls, circuit_id: str) -> "ChatHistoryRecord":
        return cls(id=f"chat_history:{circuit_id}", circuit_id=circuit_id)

    def append(self, message: ChatMessage) -> None:
        self.messages.append(message)
        self.updated_at = datetime.now(timezone.utc)
