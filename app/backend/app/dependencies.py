"""
FastAPI dependency providers.

Swap InMemoryCircuitRepo → SurrealDBCircuitRepo here once db/surreal.py exists.
Everything in the API layer imports from this module — nothing imports a concrete
repo directly.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.config import Settings, get_settings
from app.db.repositories.circuit_repo import CircuitRepository, InMemoryCircuitRepo

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

SettingsDep = Annotated[Settings, Depends(get_settings)]


# ---------------------------------------------------------------------------
# Repositories
# ---------------------------------------------------------------------------

# Single shared instance for the process lifetime (replace with connection
# pool / SurrealDB client when persistence layer is ready).
_circuit_repo: InMemoryCircuitRepo = InMemoryCircuitRepo()


def get_circuit_repo() -> CircuitRepository:
    return _circuit_repo


CircuitRepoDep = Annotated[CircuitRepository, Depends(get_circuit_repo)]
