"""
Pipeline orchestrator — coordinates detection stages in sequence.

Each stage updates the CircuitPayload in the DB and advances PipelineStage.
Halts at PENDING_REVIEW — human approval via API resumes the flow.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.config import get_settings
from app.schemas.circuit_payload import CircuitPayload, PipelineStage

logger = logging.getLogger(__name__)


@dataclass
class PipelineContext:
    circuit_id: str
    image_url: str
    registry: object


def execute_pipeline(
    circuit_id: str,
    image_url: str,
    registry: object,
) -> CircuitPayload:
    """
    Run all detection stages synchronously (called inside Celery task).
    Returns the payload at PENDING_REVIEW stage.
    """
    import asyncio
    from app.db.repositories.circuit_repo import InMemoryCircuitRepo

    loop = asyncio.new_event_loop()
    repo = InMemoryCircuitRepo()

    ctx = PipelineContext(circuit_id=circuit_id, image_url=image_url, registry=registry)

    try:
        payload = loop.run_until_complete(repo.get(circuit_id))

        from app.pipeline.breadboard.detector import detect_breadboard
        from app.pipeline.components.detector import detect_components
        from app.pipeline.wires.detector import detect_wires
        from app.pipeline.reconstruction.reconstructor import reconstruct

        payload = detect_breadboard(payload, ctx)
        loop.run_until_complete(repo.save(payload))

        payload = detect_components(payload, ctx)
        loop.run_until_complete(repo.save(payload))

        payload = detect_wires(payload, ctx)
        loop.run_until_complete(repo.save(payload))

        payload = reconstruct(payload, ctx)
        loop.run_until_complete(repo.save(payload))

        settings = get_settings()
        low_conf = payload.low_confidence_items(settings.vlm_fallback_confidence_threshold)
        if low_conf["components"] or low_conf["wires"]:
            from app.pipeline.vlm.fallback import run_vlm_fallback
            payload = run_vlm_fallback(payload, low_conf)
            loop.run_until_complete(repo.save(payload))

        payload.stage = PipelineStage.PENDING_REVIEW
        loop.run_until_complete(repo.save(payload))
        logger.info("Pipeline complete for %s — awaiting human review.", circuit_id)
        return payload

    finally:
        loop.close()
