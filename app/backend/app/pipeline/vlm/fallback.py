"""
VLM fallback — sends low-confidence items to Gemini for re-classification.

Called by the orchestrator when any component/wire falls below
settings.vlm_fallback_confidence_threshold.
"""

from __future__ import annotations

import json
import logging

import google.generativeai as genai

from app.config import get_settings
from app.schemas.circuit_payload import (
    CircuitPayload, ComponentType, Provenance, SourceType,
)

logger = logging.getLogger(__name__)


def run_vlm_fallback(
    payload: CircuitPayload,
    low_conf: dict,
) -> CircuitPayload:
    """
    Ask Gemini to re-classify low-confidence components.
    Updates provenance to VLM on reclassified items.
    """
    settings = get_settings()
    genai.configure(api_key=settings.google_api_key)
    model = genai.GenerativeModel(settings.gemini_verification_model)

    for comp in low_conf.get("components", []):
        prompt = f"""A component was detected in a breadboard image with low confidence.
Current classification: {comp.type.value}
Confidence: {comp.provenance.confidence}
Bounding box: x={comp.bbox.x}, y={comp.bbox.y}, w={comp.bbox.width}, h={comp.bbox.height}

Valid types: {[t.value for t in ComponentType if t not in (ComponentType.UNKNOWN, ComponentType.WIRE)]}

Respond with ONLY the component type string from the list above. No explanation."""

        try:
            response = model.generate_content(prompt)
            reclassified = response.text.strip().upper()
            comp.type = ComponentType(reclassified)
            comp.provenance = Provenance(
                source=SourceType.VLM,
                confidence=0.8,
                model_name=settings.gemini_verification_model,
            )
            logger.info("VLM reclassified %s as %s", comp.id, comp.type)
        except Exception as exc:
            logger.warning("VLM fallback failed for %s: %s", comp.id, exc)
            comp.provenance.needs_review = True

    return payload
