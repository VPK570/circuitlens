# Architecture

## Pipeline

```
Image Upload → Celery (blocked) → ML Detection (deferred) → Post-processing
    → VLM Fallback → Human Review Gate → Netlist Generation → ngspice Simulation
    → RAG Chatbot
```

Stages (in order): `uploaded` → `breadboard_detected` → `grid_mapped` → `component_detected` → `legs_detected` → `wires_detected` → `reconstructed` → `pending_review` → `netlist_generated` → `simulated` → `verified`.

## Schema-First

Nothing in `pipeline/`, `db/`, or `workers/` gets logic until its input/output Pydantic model exists in `schemas/`. `circuit_payload.py` is the single source of truth — all core types (`CircuitPayload`, `Component`, `Pin`, `Wire`, `Node`, `Provenance`) are defined there.

## Human Review Gate

ML/VLM output NEVER sets `Node.is_ground`/`Node.is_power`. Only `POST /circuits/{id}/approve` (accepting `ReviewApproval`) can, requiring `SourceType.HUMAN` provenance.

- `Node.suggested_ground`/`suggested_power`: ML advisory hints only, never consumed by netlist generator
- `CircuitPayload.is_ready_for_netlist()` enforces: `review_approved`, exactly one ground, human provenance on all ground/power nodes
- `PipelineStage.PENDING_REVIEW` sits between `RECONSTRUCTED` and `NETLIST_GENERATED`

## Provenance

Every `Component`, `Pin`, `Wire`, `Node` carries `Provenance(source, confidence, model_name, model_version, needs_review)`. Drives VLM-fallback routing via `low_confidence_items()`.

Thresholds (from settings): `vlm_fallback_confidence_threshold` (0.6), `human_review_confidence_threshold` (0.4).

## Netlist Generator

Registry pattern — `_GENERATORS` dict maps `ComponentType` → generator function. No if/elif. Currently active: `RESISTOR`, `LED`, `BATTERY`. Others (capacitor, diode, transistor, switch, potentiometer, photoresistor) have defined functions but commented-out registry entries.

`generate_netlist()` independently verifies a ground node exists. Two error tiers: `NetlistGenerationError` (halts) and warnings list (soft issues).

## IDs

Stable string IDs: `f"{prefix}_{uuid4().hex[:8]}"` — never array indices. Prefixes: `comp_`, `pin_`, `wire_`, `node_`, `bb_`, `circuit_`, `snap_`, `history_`. Enables partial updates without invalidating references.

## Testing

`SpiceRunner.executor` is injectable — tests stub the ngspice call and never need PySpice installed. Repositories follow a `CircuitRepository` Protocol so tests can swap in `InMemoryCircuitRepo`.
