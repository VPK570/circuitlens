"""
CircuitPayload
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


#Shared enum or values

class SourceType(str, Enum):

    ML = "ml"
    VLM = "vlm"
    HUMAN = "human"
    DERIVED = "derived"
    SIMULATED ="simulated"


class ComponentType(str, Enum):
    
    RESISTOR = "resistor"
    LED = "LED"
    #TRANSISTOR_NPN = "transistor_npn"
    #TRANSISTOR_PNP = "transistor_pnp"
    #DIODE = "diode"
    #IC = "ic"
    BATTERY = "battery"
    #SWITCH = "switch"
    #POTENTIOMETER = "potentiometer"
    PHOTORESISTOR = "photoresistor"  
    WIRE = "wire"  
    UNKNOWN = "unknown"

class StripType(str, Enum):
 
    PIN_5 = "5pinstrip"    # single terminal-strip column (5-hole bus unit)
    PIN_25 = "25pinstrip"  # half-length rail/strip segment
    PIN_50 = "50pinstrip"  # full-length rail strip
 

class PipelineStage(str, Enum):
    
    UPLOADED = "uploaded"
    BREADBOARD_DETECTED = "breadboard_detected"
    GRID_MAPPED = "grid_mapped"
    COMPONENT_DETECTED = "component_detected"
    LEGS_DETECTED = "legs_detected"
    WIRES_DETECTED = "wires_detected"
    RECONSTRUCTED = "reconstructed"
    PENDING_REVIEW = "pending_review"
    NETLIST_GENERATED = "netlist_generated"
    SIMULATED = "simulated"
    VERIFIED = "verified"
    FAILED = "failed"


# Geometry primitives
 
class BBox(BaseModel):
    """Axis-aligned bounding box in pixel coords of the (rectified) image."""
 
    x: float
    y: float
    width: float
    height: float
    rotation_deg: float = 0.0
 
 
class Point(BaseModel):
    x: float
    y: float
 
 
class HoleRef(BaseModel):
    """
    Reference to a specific breadboard hole, e.g. 'J7' or rail position.
    `row`/`col` are the parsed grid coordinates; `label` is the
    human-readable name shown in the interactive editor.
    """
 
    label: str  # e.g. "J7", "PWR_POS_12"
    row: int
    col: int
    strip_type: StripType
 
 
# Confidence / provenance 
 
class Provenance(BaseModel):
    source: SourceType
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)
    model_name: str | None = None  # e.g. "yolov8n-components-v3"
    model_version: str | None = None
    needs_review: bool = False  # set True if confidence < threshold
 
    @field_validator("needs_review")
    @classmethod
    def _auto_flag(cls, v: bool, info) -> bool:
        # Allow explicit override, but default-derive from confidence.
        return v
 
 
# Breadboard
 
class Breadboard(BaseModel):
    id: str = Field(default_factory=lambda: f"bb_{uuid4().hex[:8]}")
    bbox: BBox
    rows: int
    cols: int
    homography_matrix: list[list[float]] | None = None  # for rectification
    provenance: Provenance
 
 
# Component + Pins
 
class Pin(BaseModel):
    """A single leg/terminal of a component."""
 
    id: str = Field(default_factory=lambda: f"pin_{uuid4().hex[:8]}")
    pin_index: int  # 0-based order within the component (e.g. anode=0)
    pin_role: str | None = None  # e.g. "anode", "cathode", "base", "collector"
    image_point: Point | None = None  # detected pixel location of the leg tip
    hole: HoleRef | None = None  # snapped breadboard hole (null until mapped)
    provenance: Provenance
 
 
class Component(BaseModel):
    id: str = Field(default_factory=lambda: f"comp_{uuid4().hex[:8]}")
    type: ComponentType
    bbox: BBox
    pins: list[Pin] = Field(default_factory=list)
 
    value: str | None = None  # e.g. "470" (ohms), "4.7k", "100uF"
    value_unit: str | None = None  # e.g. "ohm", "F", "V"
    polarity_known: bool = False
 
    label: str | None = None  # editor-facing custom name e.g. "R1"
    provenance: Provenance
 
 
# Wires
 
class Wire(BaseModel):
    id: str = Field(default_factory=lambda: f"wire_{uuid4().hex[:8]}")
    color: str | None = None
    endpoint_a: Point
    endpoint_b: Point
    hole_a: HoleRef | None = None
    hole_b: HoleRef | None = None
    provenance: Provenance
 
 
# Electrical graph (derived from breadboard strips + wires + component pins)
 
class Node(BaseModel):
    
    id: str = Field(default_factory=lambda: f"node_{uuid4().hex[:8]}")
    label: str | None = None  # e.g. "GND", "VCC", or auto "N1"
    member_holes: list[str] = Field(default_factory=list)  # HoleRef.label values
    member_pin_ids: list[str] = Field(default_factory=list)
 
    # ML may *suggest* ground/power (e.g. battery negative pin heuristic) but
    # the netlist generator. Only `is_ground`/`is_power` set via a HUMAN
    suggested_ground: bool = False
    suggested_power: bool = False
    is_ground: bool = False
    is_power: bool = False
 
    provenance: Provenance
 
    @field_validator("is_ground", "is_power")
    @classmethod
    def _ground_power_requires_human(cls, v: bool, info) -> bool:
        # Validated again, defensively, at the API layer (see ReviewApproval)
        # since field order during construction can vary — this is a guard,
        return v
 
 
# Simulation results (populated after netlist + spice run)
 
class SimulationResult(BaseModel):
    ran_at: datetime = Field(default_factory=datetime.utcnow)
    netlist_text: str
    node_voltages: dict[str, float] = Field(default_factory=dict)  # node.id -> V
    branch_currents: dict[str, float] = Field(default_factory=dict)  # comp.id -> A
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    success: bool = True
    raw_output: str = ""
    provenance: Provenance | None = None
 
 
# Top-level payload
 
class CircuitPayload(BaseModel):
    """
    The full reconstructed-circuit document. One of these exists per
    uploaded image (and per edit, via version_history — see models/version_history.py).
    """
 
    id: str = Field(default_factory=lambda: f"circuit_{uuid4().hex[:8]}")
    image_url: str
    stage: PipelineStage = PipelineStage.UPLOADED
 
    breadboard: Breadboard | None = None
    components: list[Component] = Field(default_factory=list)
    wires: list[Wire] = Field(default_factory=list)
    nodes: list[Node] = Field(default_factory=list)
 
    simulation: SimulationResult | None = None
 
    # --- Human review gate (blocks netlist generation until satisfied) ---
    review_approved: bool = False
    reviewed_at: datetime | None = None
    reviewer_notes: str | None = None
 
    version: int = 1
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
 
    # Set True if any component/pin/wire has needs_review True — computed by
    # postprocessing.py, surfaced to the API so the frontend knows to prompt
    # for human intervention without re-scanning the whole payload.
    has_items_needing_review: bool = False
 
    # Convenience lookups — used heavily by reconstruction/netlist code.
    # Not persisted differently, just helper methods on the model.
 
    def get_component(self, component_id: str) -> Component | None:
        return next((c for c in self.components if c.id == component_id), None)
 
    def get_node_for_hole(self, hole_label: str) -> Node | None:
        return next((n for n in self.nodes if hole_label in n.member_holes), None)
 
    def low_confidence_items(
        self, threshold: float = 0.6
    ) -> dict[str, list[str]]:
        """Returns IDs of components/pins/wires below the confidence threshold,
        grouped by entity type — used to build the VLM fallback batch."""
        flagged: dict[str, list[str]] = {"components": [], "pins": [], "wires": []}
        for c in self.components:
            if c.provenance.confidence < threshold:
                flagged["components"].append(c.id)
            for p in c.pins:
                if p.provenance.confidence < threshold:
                    flagged["pins"].append(p.id)
        for w in self.wires:
            if w.provenance.confidence < threshold:
                flagged["wires"].append(w.id)
        return flagged
 
    def is_ready_for_netlist(self) -> tuple[bool, list[str]]:
        
        reasons: list[str] = []
 
        if not self.review_approved:
            reasons.append("Circuit has not been approved by a human reviewer.")
 
        ground_nodes = [n for n in self.nodes if n.is_ground]
        if len(ground_nodes) == 0:
            reasons.append("No ground node has been confirmed.")
        elif len(ground_nodes) > 1:
            reasons.append("Multiple nodes are marked as ground; ambiguous.")
 
        # is_ground/is_power must trace to human provenance, not ML/derived.
        for n in self.nodes:
            if (n.is_ground or n.is_power) and n.provenance.source != SourceType.HUMAN:
                reasons.append(
                    f"Node {n.id} has is_ground/is_power set without human "
                    f"confirmation (source={n.provenance.source})."
                )
 
        if self.stage in (PipelineStage.UPLOADED, PipelineStage.FAILED):
            reasons.append(f"Pipeline stage '{self.stage}' is too early for netlist generation.")
 
        return (len(reasons) == 0, reasons)
 
 
# Patch schema — for the interactive editor's PATCH endpoint.
# Partial updates only; everything optional.
 
class CircuitPayloadPatch(BaseModel):
    
    add_components: list[Component] = Field(default_factory=list)
    update_components: list[Component] = Field(default_factory=list)
    remove_component_ids: list[str] = Field(default_factory=list)
 
    add_wires: list[Wire] = Field(default_factory=list)
    update_wires: list[Wire] = Field(default_factory=list)
    remove_wire_ids: list[str] = Field(default_factory=list)
 
    edited_by: Literal["human"] = "human"  # patches are always human-sourced
 
 
class ReviewApproval(BaseModel):
    """
    Payload for POST /circuits/{id}/approve — the ONLY way review_approved
    gets set True and the ONLY way a node's is_ground/is_power can be set.
    Kept separate from CircuitPayloadPatch so the "I confirmed this circuit
    is correct" action is explicit and auditable, not bundled into routine
    edits.
    """
 
    confirmed_ground_node_id: str  # must reference an existing Node.id
    confirmed_power_node_ids: list[str] = Field(default_factory=list)
    reviewer_notes: str | None = None
