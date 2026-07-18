# CircuitLens Backend

Breadboard photo → SPICE netlist → ngspice simulation → LLM chatbot.

```sh
pip install -e ".[dev,simulation]" && cp .env.example .env && uvicorn app.main:app
```

## Features

- **Pipeline**: Image upload → ML detection (deferred) → VLM fallback → Human Review Gate → netlist generation → ngspice simulation → RAG chatbot
- **Schema-first**: All data contracts in `app/schemas/` — no pipeline logic written until its I/O model exists
- **Human Review Gate**: ML never sets ground/power nodes — only `POST /circuits/{id}/approve` with human provenance can
- **Provenance**: Every entity tracks `source` (ml/vlm/human/derived/simulated) and `confidence`
- **Netlist Generator**: Registry pattern — one function per `ComponentType`, no if/elif chains
- **Injectability**: `SpiceRunner.executor` is swappable — tests never need real ngspice

## Docs

| File | What |
|------|------|
| [docs/setup.md](docs/setup.md) | Dev environment setup |
| [docs/api.md](docs/api.md) | Full API reference with curl examples |
| [docs/architecture.md](docs/architecture.md) | Pipeline, schema-first, human review gate, provenance |
| [docs/configuration.md](docs/configuration.md) | All environment variables |
| [docs/deployment.md](docs/deployment.md) | Docker, Docker Compose, production |
| [docs/extending.md](docs/extending.md) | Adding components, detectors, repos |
| [docs/contributing.md](docs/contributing.md) | Code style, tests, PR workflow |
| [docs/faq.md](docs/faq.md) | Common questions |

## Tech Stack

FastAPI, Pydantic, Celery, Redis, SurrealDB, ngspice/PySpice, Google Generative AI (Gemini).

License: MIT
