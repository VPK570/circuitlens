"""
Celery tasks — full ML pipeline per circuit.

Task chain:
    run_pipeline  (entry point, called by POST /circuits/{id}/process)
        → _detect_components
        → _detect_legs
        → _detect_wires
        → _reconstruct
        → _trigger_vlm_fallback  (if low-confidence items exist)
        → stage set to PENDING_REVIEW (halts — human approves via API)
"""

from __future__ import annotations

import logging

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name="pipeline.run")
def run_pipeline(self, circuit_id: str, image_url: str) -> dict:
    """
    Entry-point task. Runs full detection pipeline in-process.
    Models loaded from registry (warm after first call).
    """
    from app.ml_models.registry import get_registry
    from app.pipeline.orchestrator import execute_pipeline

    logger.info("Starting pipeline for circuit %s", circuit_id)
    self.update_state(state="STARTED", meta={"circuit_id": circuit_id, "stage": "starting"})

    try:
        registry = get_registry()
        result = execute_pipeline(circuit_id, image_url, registry)
        return {"circuit_id": circuit_id, "stage": result.stage.value, "status": "success"}
    except Exception as exc:
        logger.error("Pipeline failed for %s: %s", circuit_id, exc)
        self.update_state(state="FAILURE", meta={"circuit_id": circuit_id, "error": str(exc)})
        raise
