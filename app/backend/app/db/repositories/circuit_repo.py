"""
Circuit repository — thin abstraction over SurrealDB.

All methods are async and raise DatabaseError on infrastructure failures.
CircuitNotFoundError is raised (not DatabaseError) when a record simply
doesn't exist — callers distinguish the two.
"""

from __future__ import annotations

from typing import Protocol

from app.core.exceptions import CircuitNotFoundError, DatabaseError
from app.schemas.circuit_payload import CircuitPayload


class CircuitRepository(Protocol):
    """Interface every concrete repo (SurrealDB, in-memory test stub) must satisfy."""

    async def get(self, circuit_id: str) -> CircuitPayload:
        ...

    async def save(self, payload: CircuitPayload) -> CircuitPayload:
        ...

    async def list_all(self, limit: int = 50, offset: int = 0) -> list[CircuitPayload]:
        ...

    async def delete(self, circuit_id: str) -> None:
        ...


class InMemoryCircuitRepo:
    """
    In-memory implementation used in tests and local dev without SurrealDB.
    Replace with SurrealDBCircuitRepo once app/db/surreal.py is wired up.
    """

    def __init__(self) -> None:
        self._store: dict[str, CircuitPayload] = {}

    async def get(self, circuit_id: str) -> CircuitPayload:
        try:
            return self._store[circuit_id]
        except KeyError:
            raise CircuitNotFoundError(circuit_id)

    async def save(self, payload: CircuitPayload) -> CircuitPayload:
        self._store[payload.id] = payload
        return payload

    async def list_all(self, limit: int = 50, offset: int = 0) -> list[CircuitPayload]:
        items = list(self._store.values())
        return items[offset : offset + limit]

    async def delete(self, circuit_id: str) -> None:
        if circuit_id not in self._store:
            raise CircuitNotFoundError(circuit_id)
        del self._store[circuit_id]


from app.db.surreal import get_surreal_client


class SurrealDBCircuitRepo:
    """
    Production repository backed by SurrealDB.
    Wire this up in app/dependencies.py once SurrealDB is running.
    """

    TABLE = "circuits"

    async def get(self, circuit_id: str) -> CircuitPayload:
        try:
            async with get_surreal_client() as db:
                record = await db.select(f"{self.TABLE}:{circuit_id}")
        except DatabaseError:
            raise
        except Exception as exc:
            raise DatabaseError(f"Failed to fetch circuit: {exc}") from exc

        if not record:
            raise CircuitNotFoundError(circuit_id)

        return CircuitPayload.model_validate(record)

    async def save(self, payload: CircuitPayload) -> CircuitPayload:
        data = payload.model_dump(mode="json")
        try:
            async with get_surreal_client() as db:
                await db.upsert(f"{self.TABLE}:{payload.id}", data)
        except DatabaseError:
            raise
        except Exception as exc:
            raise DatabaseError(f"Failed to save circuit: {exc}") from exc
        return payload

    async def list_all(self, limit: int = 50, offset: int = 0) -> list[CircuitPayload]:
        try:
            async with get_surreal_client() as db:
                records = await db.query(
                    f"SELECT * FROM {self.TABLE} LIMIT {limit} START {offset};"
                )
        except DatabaseError:
            raise
        except Exception as exc:
            raise DatabaseError(f"Failed to list circuits: {exc}") from exc

        rows = records[0].get("result", []) if records else []
        return [CircuitPayload.model_validate(r) for r in rows]

    async def delete(self, circuit_id: str) -> None:
        try:
            async with get_surreal_client() as db:
                result = await db.delete(f"{self.TABLE}:{circuit_id}")
        except DatabaseError:
            raise
        except Exception as exc:
            raise DatabaseError(f"Failed to delete circuit: {exc}") from exc

        if not result:
            raise CircuitNotFoundError(circuit_id)
