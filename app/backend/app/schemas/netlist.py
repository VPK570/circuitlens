"""Request/response schemas for netlist endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class NetlistGenerateRequest(BaseModel):
    """POST /circuits/{id}/netlist — body is empty but kept for future options."""
    force: bool = Field(
        default=False,
        description="Re-generate even if netlist already exists for this version.",
    )


class NetlistResponse(BaseModel):
    """Returned after successful netlist generation."""
    circuit_id: str
    version: int
    netlist_text: str
    warnings: list[str] = Field(default_factory=list)
