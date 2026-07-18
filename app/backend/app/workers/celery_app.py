"""Celery application instance."""

from __future__ import annotations

from celery import Celery
from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "circuitlens",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.tasks_pipeline"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
)
