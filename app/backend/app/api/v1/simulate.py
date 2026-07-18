"""
Simulate endpoint — POST /circuits/{id}/process triggers Celery pipeline.
GET /circuits/{id}/status returns job status.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.core.exceptions import CircuitNotFoundError, DatabaseError
from app.dependencies import CircuitRepoDep
from app.schemas.jobs import JobResult, JobStatus
from app.workers.tasks_pipeline import run_pipeline

router = APIRouter(prefix="/circuits", tags=["pipeline"])


@router.post("/{circuit_id}/process", response_model=JobResult)
async def trigger_pipeline(circuit_id: str, repo: CircuitRepoDep) -> JobResult:
    """Enqueue ML pipeline for a circuit. Circuit must exist and be at UPLOADED stage."""
    try:
        payload = await repo.get(circuit_id)
    except CircuitNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    task = run_pipeline.delay(circuit_id, payload.image_url)

    return JobResult(
        job_id=task.id,
        circuit_id=circuit_id,
        status=JobStatus.PENDING,
        stage="starting",
    )


@router.get("/{circuit_id}/status/{job_id}", response_model=JobResult)
async def get_job_status(circuit_id: str, job_id: str) -> JobResult:
    """Poll Celery task status."""
    from app.workers.celery_app import celery_app
    task = celery_app.AsyncResult(job_id)

    status_map = {
        "PENDING": JobStatus.PENDING,
        "STARTED": JobStatus.RUNNING,
        "SUCCESS": JobStatus.SUCCESS,
        "FAILURE": JobStatus.FAILURE,
        "REVOKED": JobStatus.REVOKED,
    }

    meta = task.info or {}
    return JobResult(
        job_id=job_id,
        circuit_id=circuit_id,
        status=status_map.get(task.state, JobStatus.PENDING),
        stage=meta.get("stage"),
        error=str(meta) if task.state == "FAILURE" else None,
    )
