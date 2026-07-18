"""Breadboard detection stage — locates breadboard in image, computes homography."""

from __future__ import annotations

import logging
from uuid import uuid4

from app.schemas.circuit_payload import (
    BBox, Breadboard, CircuitPayload, PipelineStage, Provenance, SourceType,
)

logger = logging.getLogger(__name__)


def detect_breadboard(payload: CircuitPayload, ctx: object) -> CircuitPayload:
    """
    Stub — replace with real CV logic (homography via YOLO + OpenCV findHomography).
    Sets payload.breadboard and advances stage to BREADBOARD_DETECTED.
    """
    logger.info("Detecting breadboard for %s", payload.id)

    payload.breadboard = Breadboard(
        id=f"bb_{uuid4().hex[:8]}",
        bbox=BBox(x=0, y=0, width=800, height=600),
        rows=30,
        cols=63,
        provenance=Provenance(source=SourceType.ML, confidence=0.9),
    )
    payload.stage = PipelineStage.BREADBOARD_DETECTED
    return payload
