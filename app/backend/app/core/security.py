"""
API key authentication middleware.

Reads X-API-Key header and compares against settings.api_key.
Set API_KEY= in .env. If empty, auth is disabled (dev mode).
"""

from __future__ import annotations

from fastapi import Header, HTTPException, status
from app.config import get_settings


async def verify_api_key(x_api_key: str | None = Header(default=None)) -> None:
    settings = get_settings()
    if not settings.api_key:
        return  # auth disabled in dev
    if x_api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key header.",
        )
