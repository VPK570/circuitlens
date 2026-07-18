"""
Model registry — loads YOLO/segmentation models once at worker startup.

Usage:
    from app.ml_models.registry import get_registry
    registry = get_registry()
    results = registry.component_detector("image.jpg")
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class ModelRegistry:
    component_detector: object = field(default=None)
    leg_detector: object = field(default=None)
    wire_segmenter: object = field(default=None)


_registry: ModelRegistry | None = None


def get_registry() -> ModelRegistry:
    global _registry
    if _registry is not None:
        return _registry

    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise RuntimeError(
            "ML dependencies not installed. Run: pip install -e '.[ml]'"
        ) from exc

    settings = get_settings()
    weights_dir = Path(settings.model_weights_dir)

    logger.info("Loading ML models from %s", weights_dir)

    _registry = ModelRegistry(
        component_detector=YOLO(str(weights_dir / settings.component_detector_weights)),
        leg_detector=YOLO(str(weights_dir / settings.leg_detector_weights)),
        wire_segmenter=YOLO(str(weights_dir / settings.wire_segmenter_weights)),
    )

    logger.info("ML models loaded.")
    return _registry
