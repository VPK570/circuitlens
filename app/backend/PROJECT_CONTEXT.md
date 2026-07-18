# CircuitLens — Project Context

Breadboard photo → SPICE netlist, with LLM chatbot. Backend + ML only (Flutter frontend built separately, treat as API consumer).

---

## 1. Architecture Overview

```
Image Upload → [Celery — blocked] → ML Detection (deferred) → Post-processing
    → VLM Fallback → Human Review Gate → Netlist Generation → ngspice Simulation
    → RAG Chatbot
```

**Schema-first:** nothing in `pipeline/`, `db/`, or `workers/` gets logic until its input/output Pydantic model exists in `schemas/`.

## 2. Setup & Dependencies

```
pip install -e ".[dev]"         # core + dev (pytest, fakeredis, ruff, mypy)
pip install -e ".[simulation]"   # add PySpice/ngspice (system ngspice may also be needed)
pip install -e ".[ml]"           # torch/ultralytics/opencv — deferred, group is empty
```

`.env` is loaded from project root by `app/config.py:Settings`. Copy `.env.example`.

### Core dependencies (always installed)
- **FastAPI** ≥0.115 — web framework
- **Pydantic** ≥2.8 + **pydantic-settings** — schemas + env config
- **Celery[redis]** ≥5.4 — task queue (scaffold only, blocked)
- **Redis** ≥5.0 — broker + cache (scaffold only)
- **SurrealDB** ≥0.3 — primary document store (scaffold only)
- **httpx** ≥0.27 — HTTP client for VLM/LLM API calls
- **anthropic** ≥0.34 — VLM fallback + LLM verification + chatbot

### Optional groups
- `simulation`: PySpice ≥1.5 (for ngspice binding)
- `ml`: torch, ultralytics, opencv — all commented out, deferred
- `dev`: pytest, pytest-asyncio, pytest-cov, fakeredis, httpx, ruff, mypy

## 3. Developer Commands

```sh
ruff check app/              # lint (E,F,I,UP,B,SIM, line-length=100)
ruff format --check app/     # format check
mypy app/                    # typecheck (pydantic plugin, py311)
pytest -m unit               # fast unit tests (no infra needed)
pytest -m integration        # needs Redis/SurrealDB
pytest                       # default: -v --tb=short --strict-markers, asyncio_mode=auto
```

Coverage config excludes `ml_models/weights/*` and `*/tests/*`.

## 4. File Status

90 Python files tracked; **5 written, 85 empty stubs**.

### Written (active code)

| File | Lines | Role |
|------|-------|------|
| `app/config.py` | 105 | Pydantic Settings loaded from `.env`. One `Settings` class, cached `get_settings()` factory. All tunable values here — never hardcoded. |
| `app/schemas/circuit_payload.py` | 313 | **Core contract of the entire system.** CircuitPayload, ReviewApproval, all enums, geometry primitives, provenance model. |
| `app/models/version_history.py` | 125 | VersionSnapshot + VersionHistoryRecord. Captures point-in-time payloads, diffs between versions. |
| `app/simulation/netlist_generator.py` | 265 | Registry-pattern netlist generation. Converts approved CircuitPayload → ngspice SPICE text. |
| `app/simulation/spice_runner.py` | 145 | SpiceRunner wraps PySpice/ngspice. Injected executor for testability. `run_simulation()` convenience entry point. |

### Empty stubs (all other `.py` files — 85 total)

- `app/main.py` — FastAPI app entry point
- `app/dependencies.py` — FastAPI dependency injection
- `app/api/router.py` + `v1/{circuits,chat,simulate,health}.py` — REST endpoints
- `app/schemas/{detection,netlist,simulation,chat,jobs}.py` — additional Pydantic schemas
- `app/simulation/llm_verification.py` — LLM post-simulation sanity check
- `app/pipeline/` — orchestrator + 7 sub-packages (component detection, wire segmentation, breadboard detection, grid mapping, reconstruction, VLM client + fallback)
- `app/workers/` — Celery config + 3 task modules (celery_app.py is 5 lines, the rest empty)
- `app/db/` — surreal.py (SurrealDB client), redis_client.py, repositories/{circuit_repo,chat_repo}.py
- `app/chatbot/` — RAG pipeline (retriever, query_engine, rag_pipeline, prompt_templates)
- `app/ml_models/` — registry.py + configs/
- `app/core/` — exceptions.py, security.py, logging.py
- `app/models/{circuit,chat_history}.py` — SurrealDB ORM models
- `tests/{unit,integration}/*.py` — test files
- `ml_training/` — training scripts (component_detector, wire_segmenter, leg_detector, dataset generator)
- `scripts/{seed_db,run_pipeline_local}.py` — operational scripts

Also empty: `README.md`, `docker-compose.yml`, `Dockerfile`.

## 5. Schema Reference (`circuit_payload.py`)

This single file defines the entire data model. Every other module's I/O traces to these types.

### Enums

```
SourceType        — ML | VLM | HUMAN | DERIVED | SIMULATED
ComponentType     — RESISTOR | LED | BATTERY | PHOTORESISTOR | WIRE | UNKNOWN
                     (CAPACITOR, DIODE, TRANSISTOR_NPN/P, SWITCH, POTENTIOMETER commented)
StripType         — PIN_5 | PIN_25 | PIN_50  (breadboard strip segments)
PipelineStage     — UPLOADED → BREADBOARD_DETECTED → GRID_MAPPED → COMPONENT_DETECTED
                     → LEGS_DETECTED → WIRES_DETECTED → RECONSTRUCTED → PENDING_REVIEW
                     → NETLIST_GENERATED → SIMULATED → VERIFIED → FAILED
```

### Core models

```
Provenance        — Every entity carries this. Fields: source, confidence (0-1),
                     model_name, model_version, needs_review. Drives VLM fallback routing.

BBox              — Axis-aligned bounding box (x, y, width, height, rotation_deg)
Point             — Simple (x, y) coordinate
HoleRef           — Breadboard hole reference {label, row, col, strip_type}

Breadboard        — {id, bbox, rows, cols, homography_matrix, provenance}

Pin               — Component terminal {id, pin_index, pin_role, image_point, hole, provenance}
Component         — {id, type, bbox, pins[], value, value_unit, polarity_known, label, provenance}
Wire              — {id, color, endpoint_a, endpoint_b, hole_a, hole_b, provenance}

Node              — Electrical node (derived) {id, label, member_holes, member_pin_ids,
                     suggested_ground, suggested_power, is_ground, is_power, provenance}

SimulationResult  — {netlist_text, node_voltages{}, branch_currents{}, warnings[], errors[],
                     success, raw_output, provenance}
```

### CircuitPayload (top-level document)

```
CircuitPayload:
  id, image_url, stage, version
  breadboard: Breadboard | None
  components: Component[]
  wires: Wire[]
  nodes: Node[]
  simulation: SimulationResult | None
  review_approved: bool         ← blocks netlist gen until True
  reviewed_at: datetime | None
  reviewer_notes: str | None
  has_items_needing_review: bool

  Methods:
    get_component(id)           — lookup by id
    get_node_for_hole(label)    — find node containing a hole
    low_confidence_items(threshold) — returns {components[], pins[], wires[]} below threshold
    is_ready_for_netlist()      — returns (bool, reasons[]); enforces review_approved,
                                  exactly one ground, human provenance on ground/power
```

### Patch schemas

```
CircuitPayloadPatch:
  add_components, update_components, remove_component_ids
  add_wires, update_wires, remove_wire_ids
  edited_by: Literal["human"]

ReviewApproval (POST /circuits/{id}/approve):
  confirmed_ground_node_id: str   ← must reference existing Node.id
  confirmed_power_node_ids: str[]
  reviewer_notes: str | None
```

## 6. Design Rules & Hard Constraints

### Human Review Gate

ML/VLM output NEVER sets `Node.is_ground`/`Node.is_power`. Only `ReviewApproval` (with `SourceType.HUMAN`) can. `Node.suggested_ground`/`suggested_power` are advisory only — never consumed by the netlist generator.

`CircuitPayload.is_ready_for_netlist()` enforces:
1. `review_approved == True`
2. Exactly one ground node
3. All ground/power nodes have `SourceType.HUMAN` provenance
4. Stage not `UPLOADED` or `FAILED`

`PipelineStage.PENDING_REVIEW` sits between `RECONSTRUCTED` and `NETLIST_GENERATED`. Pipeline halts until approve endpoint resumes it.

`CircuitPayloadPatch` (general edits) and `ReviewApproval` (approval action) are separate schemas by design.

### Provenance

Every `Component`, `Pin`, `Wire`, `Node` carries `Provenance`. Thresholds (from settings, never hardcoded):
- `vlm_fallback_confidence_threshold` = 0.6 — below this triggers VLM re-check
- `human_review_confidence_threshold` = 0.4 — below this flags `needs_review`

`low_confidence_items()` returns entities below a threshold for batching VLM calls.

### Netlist Generator

Registry pattern: `_GENERATORS` dict (`ComponentType` → function). No if/elif chains.

**Actively registered:** RESISTOR, LED, BATTERY.
**Defined but commented out:** capacitor, diode, transistor_npn/pnp, switch, potentiometer, photoresistor. Keep functions present, keep registry entries commented — do not activate without explicit instruction.

`generate_netlist()` independently verifies ground exists (separate from `is_ready_for_netlist()`), but does NOT re-check human approval (trusts API layer).

Two error tiers:
- `NetlistGenerationError` — halts generation (structural problems)
- Warnings list — soft issues emitted alongside netlist

### IDs

Stable string IDs: `f"{prefix}_{uuid4().hex[:8]}"`. Prefixes: `comp_`, `pin_`, `wire_`, `node_`, `bb_`, `circuit_`, `snap_`, `history_`. Never array indices — enables partial updates without invalidating references.

### ML Scope (hard limit)

Only resistor, LED, battery modeled end-to-end. Other component types: code may exist (stubbed functions, commented registry entries) but must stay inactive. Do not expand without explicit instruction.

### Blocked Items

Celery worker infrastructure: in-process vs remote ML inference is undecided. **Do not write logic into** `celery_app.py` or `tasks_pipeline.py` until resolved. `celery_app.py` currently has 5 lines (imports + Celery app instance) — keep it that way.

ML dependency group (`torch`, `ultralytics`, `opencv`) is empty — all commented out in `pyproject.toml`. Do not uncomment without explicit instruction.

## 7. Code Conventions

- **Standalone validation**: every new file gets `python3 -c "import <module>"` smoke test before considered done
- **Test against hand-built payloads first** — no need for ML pipeline to validate schema/netlist/simulation
- **Deferred scope**: keep code present but inactive (commented registry entries, unregistered functions). Do not delete, do not activate.
- **File delivery**: write into actual nested path (e.g. `app/schemas/circuit_payload.py`)
- **Tunable values**: always from `settings`, never hardcoded
- **Testability**: `SpiceRunner.executor` is injectable; tests use stubs, never need ngspice

## 8. Version History Model

`app/models/version_history.py` provides:
- `VersionSnapshot` — point-in-time capture of a CircuitPayload (id, circuit_id, version, payload_snapshot, change_summary, changed_by_source, created_at)
- `VersionHistoryRecord` — SurrealDB document holding snapshots[] per circuit (id, circuit_id). Methods: append(), latest(), get_version(), diff(version_a, version_b)
- `diff()` compares two versions across components, wires, nodes, stage, and review_approved fields

Used by PATCH and approve endpoints to maintain audit trail.

## 9. SpiceRunner Details

`app/simulation/spice_runner.py`:

- `SpiceRunner` dataclass with injectable `executor: NetlistExecutor` for testability
- `_run_with_pyspice()` — lazy imports PySpice only when called, so module loads without the optional dep
- `_parse_analysis()` — handles both PySpice analysis objects and raw dict fallback
- `parse_raw_ngspice_text()` — regex-based parser for CLI-style ngspice output
- `run_simulation()` — convenience one-liner entry point
- Separate `SpiceRunnerError` from `NetlistGenerationError` (different fault domains)
