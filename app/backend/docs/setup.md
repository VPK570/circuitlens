# Setup

## Prerequisites

- Python 3.11+
- Redis 7+ (optional in dev — chat/ Celery broker)
- SurrealDB (optional in dev — default repo is in-memory)
- ngspice (optional — needed only for simulation, see `simulation` dep group)

## Quick Start

```sh
git clone <repo> && cd app/backend
python3 -m venv .venv && source .venv/bin/activate

# core + dev tools (lint, typecheck, test)
pip install -e ".[dev]"

# add simulation support (PySpice + ngspice binding)
pip install -e ".[dev,simulation]"

# add ML support (torch, ultralytics, opencv — deferred scope)
pip install -e ".[dev,simulation,ml]"
```

Copy the env template and edit at minimum `GOOGLE_API_KEY`:

```sh
cp .env.example .env
```

Run the server:

```sh
uvicorn app.main:app --reload
```

Verify: `curl http://localhost:8000/health`

## Docker Compose

```sh
docker compose up --build
```

Starts API (port 8000), Celery worker, SurrealDB (port 8001), and Redis (port 6379). The API is backed by SurrealDB in this mode.

## Verifying

| Check | Command |
|-------|---------|
| API alive | `curl localhost:8000/health` |
| OpenAPI docs | open `http://localhost:8000/docs` |
| ReDoc | open `http://localhost:8000/redoc` |
