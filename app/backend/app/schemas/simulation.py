"""Request/response schemas for simulation endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SimulationRunRequest(BaseModel):
    """POST /circuits/{id}/simulate."""
    force: bool = Field(
        default=False,
        description="Re-run simulation even if results already exist for this version.",
    )


class SimulationResponse(BaseModel):
    """Returned after ngspice run."""
    circuit_id: str
    version: int
    success: bool
    node_voltages: dict[str, float] = Field(default_factory=dict)
    branch_currents: dict[str, float] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    raw_output: str | None = None
