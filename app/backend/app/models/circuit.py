"""
SurrealDB ORM model for circuit records.

Thin wrapper — CircuitPayload is the source of truth.
This exists for type-safe DB layer operations and future index/relation definitions.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pydantic import BaseModel, Field
from app.schemas.circuit_payload import CircuitPayload, PipelineStage


class CircuitRecord(BaseModel):
    """Mirrors CircuitPayload but with SurrealDB record metadata."""

    id: str
    circuit_id: str
    payload: CircuitPayload
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def from_payload(cls, payload: CircuitPayload) -> "CircuitRecord":
        return cls(id=f"circuits:{payload.id}", circuit_id=payload.id, payload=payload)

    def to_payload(self) -> CircuitPayload:
        return self.payload
