"""
SurrealDB async client wrapper.

Usage:
    async with get_surreal_client() as db:
        await db.create("circuits", {...})

The client is intentionally NOT a singleton — each request gets a fresh
connection from the pool. Replace with connection pooling if needed under load.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from surrealdb import Surreal

from app.config import get_settings
from app.core.exceptions import DatabaseError


@asynccontextmanager
async def get_surreal_client() -> AsyncGenerator[Surreal, None]:
    settings = get_settings()
    db = Surreal(settings.surrealdb_url)
    try:
        await db.connect()
        await db.signin({"user": settings.surrealdb_user, "pass": settings.surrealdb_pass})
        await db.use(settings.surrealdb_namespace, settings.surrealdb_database)
        yield db
    except Exception as exc:
        raise DatabaseError(f"SurrealDB connection failed: {exc}") from exc
    finally:
        await db.close()
