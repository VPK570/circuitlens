"""Output shapes for ML detection pipeline stages."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.circuit_payload import BBox, ComponentType, Provenance


class DetectedComponent(BaseModel):
    """Single component detection output from YOLO."""
    id: str
    type: ComponentType
    bbox: BBox
    provenance: Provenance


class DetectedLeg(BaseModel):
    """Single component leg/pin detection output."""
    id: str
    component_id: str
    pin_index: int
    image_x: float
    image_y: float
    provenance: Provenance


class DetectedWire(BaseModel):
    """Wire segment detection output."""
    id: str
    color: str | None = None
    start_x: float
    start_y: float
    end_x: float
    end_y: float
    provenance: Provenance


class DetectionStageResult(BaseModel):
    """Full output of one ML detection stage."""
    stage: str
    components: list[DetectedComponent] = Field(default_factory=list)
    legs: list[DetectedLeg] = Field(default_factory=list)
    wires: list[DetectedWire] = Field(default_factory=list)
    raw_model_output: dict = Field(default_factory=dict)
