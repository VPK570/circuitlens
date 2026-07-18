# AGENTS.md — CircuitLens

Breadboard photo → SPICE netlist, with LLM chatbot. Backend + ML only (Flutter frontend built separately, treat as API consumer).

## Setup

```sh
pip install -e ".[dev]"      # core + dev deps (pytest, fakeredis, ruff, mypy)
pip install -e ".[simulation]" # add PySpice/ngspice
pip install -e ".[ml]"        # add torch/ultralytics/opencv (deferred — ml group is empty)
```

`.env` is loaded by Pydantic Settings from `app/config.py`. Copy `.env.example`.

## Commands

```sh
ruff check app/              # lint (E,F,I,UP,B,SIM, line-length=100)
ruff format --check app/     # format check
mypy app/                    # typecheck (pydantic plugin, py311)
pytest -m unit               # fast unit tests (no infra needed)
pytest -m integration        # needs Redis/SurrealDB
pytest                       # default: -v --tb=short --strict-markers, asyncio_mode=auto
```

## Architecture

Pipeline: Image → Celery (blocked) → ML detection (torch/YOLO/opencv, deferred) → Post-processing → VLM fallback → **Human Review Gate** → Netlist generation → ngspice simulation → RAG chatbot.

**Schema-first:** nothing in `pipeline/`, `db/`, or `workers/` gets logic until its input/output Pydantic model exists in `schemas/`. `circuit_payload.py` is THE core contract (311 lines, all active).

### Human Review Gate (hard constraint)

ML/VLM output NEVER sets `Node.is_ground`/`Node.is_power`. Only `POST /circuits/{id}/approve` (accepting `ReviewApproval` schema) can, requiring `SourceType.HUMAN` provenance.

- `Node.suggested_ground`/`suggested_power`: ML advisory hints only, never consumed by netlist generator
- `CircuitPayload.is_ready_for_netlist()` enforces: `review_approved`, exactly one ground, human provenance on all ground/power nodes, stage not too early
- `PipelineStage.PENDING_REVIEW` sits between `RECONSTRUCTED` and `NETLIST_GENERATED` — pipeline halts until approve endpoint resumes it
- `CircuitPayloadPatch` (general edits) and `ReviewApproval` (approval action) are separate schemas

### Provenance

Every `Component`, `Pin`, `Wire`, `Node` carries `Provenance(source: ml|vlm|human|derived|simulated, confidence: 0-1, model_name, model_version, needs_review)`. Drives VLM-fallback routing via `low_confidence_items()`.

Thresholds: `settings.vlm_fallback_confidence_threshold` (0.6), `settings.human_review_confidence_threshold` (0.4) — always from settings, never hardcoded.

### Netlist Generator

Registry pattern: `_GENERATORS` dict maps `ComponentType` → generator function. No if/elif. Currently registered: `RESISTOR`, `LED`, `BATTERY`. Others (capacitor, diode, transistor_npn/pnp, switch, potentiometer, photoresistor) have defined functions but commented-out registry entries — keep them present but inactive.

`generate_netlist()` does NOT re-check `is_ready_for_netlist()` (trusts API layer), but independently verifies ground node exists. Two error tiers: `NetlistGenerationError` (halts) and warnings list (soft issues).

Tunable values always from `settings`, never hardcoded.

### IDs

Stable string IDs: `f"{prefix}_{uuid4().hex[:8]}"` — never array indices. Enables partial updates without invalidating references (netlist, chat history, version history).

### ML Scope

Only resistor, LED, battery modeled end-to-end. Other types: code may exist (stubbed functions, commented registry entries) but must stay inactive. Do not expand without explicit instruction.

### Blocked

In-process vs remote ML inference undecided. **Do not write logic into** `app/workers/celery_app.py` or `app/workers/tasks_pipeline.py` until resolved. These files exist as empty stubs — keep them that way.

## File Status

```
app/backend/
├── pyproject.toml                # written — hatchling, optional-deps: simulation/ml/dev
├── .env.example                  # written
├── README.md                     # written (35 lines)
├── docker-compose.yml            # written — api/worker/surrealdb/redis
├── Dockerfile                    # written — python:3.11-slim + opencv deps
├── app/
│   ├── config.py                 # written — Pydantic Settings (Google AI)
│   ├── main.py                   # written — FastAPI app with CORS + lifecycle
│   ├── dependencies.py           # written — SettingsDep, CircuitRepoDep
│   ├── schemas/
│   │   ├── circuit_payload.py    # written — CircuitPayload, ReviewApproval, etc.
│   │   ├── detection.py          # written — ML detection output shapes
│   │   ├── chat.py               # written — ChatRequest/ChatResponse
│   │   ├── jobs.py               # written — Celery job envelope
│   │   ├── netlist.py            # written — NetlistRequest/Response
│   │   └── simulation.py         # written — SimulationRequest/Response
│   ├── simulation/
│   │   ├── netlist_generator.py  # written (265 lines)
│   │   ├── spice_runner.py       # written (145 lines)
│   │   └── llm_verification.py   # written (112 lines) — Gemini verification
│   ├── pipeline/
│   │   ├── breadboard/detector.py       # written
│   │   ├── components/detector.py       # written
│   │   ├── reconstruction/reconstructor.py  # written
│   │   ├── vlm/fallback.py             # written — Gemini re-classification
│   │   ├── wires/detector.py           # written
│   │   └── orchestrator.py             # written — stage sequence runner
│   ├── workers/                 # stubs — BLOCKED (Celery app + pipeline task)
│   ├── models/
│   │   ├── version_history.py   # written (125 lines)
│   │   ├── circuit.py           # written — CircuitRecord
│   │   └── chat_history.py      # written — ChatHistoryRecord
│   ├── db/
│   │   ├── surreal.py           # written — async SurrealDB client
│   │   ├── redis_client.py      # written — singleton + JSON helpers
│   │   └── repositories/
│   │       ├── circuit_repo.py  # written — InMemory + SurrealDB repos
│   │       └── chat_repo.py     # written — Redis-backed CRUD
│   ├── chatbot/
│   │   ├── prompt_templates.py  # written — system prompts
│   │   ├── rag_pipeline.py      # written — Gemini RAG pipeline
│   │   └── retriever.py         # written — payload + history context
│   ├── ml_models/
│   │   └── registry.py          # written — ModelRegistry + lazy YOLO loader
│   ├── core/
│   │   ├── exceptions.py        # written — 7 custom exceptions
│   │   ├── logging.py           # written — structured logging
│   │   └── security.py          # written — X-API-Key auth
│   └── api/
│       ├── router.py            # written — mounts v1 routers
│       └── v1/
│           ├── circuits.py      # written — CRUD + approve + netlist + simulate
│           ├── chat.py          # written — chat + clear-history
│           ├── simulate.py      # written — pipeline trigger + poll
│           └── health.py        # written — readiness/liveness
├── tests/
│   ├── unit/test_netlist_generator.py  # empty stub
│   └── */*.py                          # empty stubs
├── docs/
│   ├── setup.md                 # written — dev environment
│   ├── api.md                   # written — full API reference
│   ├── architecture.md          # written — pipeline, schema-first, review gate
│   ├── configuration.md         # written — env vars reference
│   ├── deployment.md            # written — Docker Compose, production
│   ├── extending.md             # written — adding components/detectors
│   ├── contributing.md          # written — style, tests, PRs
│   └── faq.md                   # written — common questions
├── ml_training/                # empty
└── scripts/                    # empty
```

## Conventions

- **Standalone validation**: every new file gets `python3 -c "..."` smoke test before considered done
- **Test against hand-built payloads first** — no need for ML pipeline to validate schema/netlist/simulation
- **Deferred scope**: keep code present but inactive (commented registry entries, unregistered functions)
- **File delivery**: write into actual nested path (`app/schemas/circuit_payload.py`)
