"""
Reconstruction stage — derives electrical nodes from component pins + wires.

Groups pins and wire endpoints that share the same breadboard hole into Nodes.
Sets suggested_ground / suggested_power hints (advisory only, never consumed
by netlist generator).
"""

from __future__ import annotations

import logging
from collections import defaultdict
from uuid import uuid4

from app.schemas.circuit_payload import (
    CircuitPayload, Node, PipelineStage, Provenance, SourceType,
)

logger = logging.getLogger(__name__)


def reconstruct(payload: CircuitPayload, ctx: object) -> CircuitPayload:
    """
    Build Node list from component pins + wire connections.
    Advances stage to RECONSTRUCTED.
    """
    logger.info("Reconstructing circuit topology for %s", payload.id)

    hole_to_pins: dict[str, list[str]] = defaultdict(list)
    for comp in payload.components:
        for pin in comp.pins:
            if pin.hole:
                hole_to_pins[pin.hole.label].append(pin.id)

    for wire in payload.wires:
        if wire.hole_a and wire.hole_b:
            pins_a = hole_to_pins.get(wire.hole_a.label, [])
            pins_b = hole_to_pins.get(wire.hole_b.label, [])
            merged_label = wire.hole_a.label
            hole_to_pins[merged_label] = pins_a + pins_b
            if wire.hole_b.label != merged_label:
                hole_to_pins[wire.hole_b.label] = hole_to_pins[merged_label]

    nodes: list[Node] = []
    seen_node_labels: set[str] = set()
    for hole_label, pin_ids in hole_to_pins.items():
        if hole_label in seen_node_labels:
            continue
        seen_node_labels.add(hole_label)
        nodes.append(Node(
            id=f"node_{uuid4().hex[:8]}",
            label=hole_label,
            member_holes=[hole_label],
            member_pin_ids=list(set(pin_ids)),
            provenance=Provenance(source=SourceType.DERIVED, confidence=1.0),
        ))

    payload.nodes = nodes
    payload.stage = PipelineStage.RECONSTRUCTED
    return payload
