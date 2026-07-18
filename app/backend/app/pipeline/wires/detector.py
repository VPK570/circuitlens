"""Wire detection stage — segmentation model for wire masks + color classification."""

from __future__ import annotations

import logging

from app.schemas.circuit_payload import CircuitPayload, PipelineStage

logger = logging.getLogger(__name__)


def detect_wires(payload: CircuitPayload, ctx: object) -> CircuitPayload:
    """
    Stub — replace with real segmentation inference.
    Populates payload.wires and advances stage to WIRES_DETECTED.
    """
    logger.info("Detecting wires for %s", payload.id)

    payload.stage = PipelineStage.WIRES_DETECTED
    return payload
