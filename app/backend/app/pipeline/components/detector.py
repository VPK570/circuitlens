"""Component detection stage — YOLO inference for component bboxes + types."""

from __future__ import annotations

import logging
from uuid import uuid4

from app.schemas.circuit_payload import (
    CircuitPayload, Component, ComponentType, BBox, PipelineStage, Provenance, SourceType,
)

logger = logging.getLogger(__name__)


def detect_components(payload: CircuitPayload, ctx: object) -> CircuitPayload:
    """
    Stub — replace with real YOLO inference.
    Populates payload.components and advances stage to COMPONENT_DETECTED.
    """
    logger.info("Detecting components for %s", payload.id)

    payload.stage = PipelineStage.COMPONENT_DETECTED
    return payload
