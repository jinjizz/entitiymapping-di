"""Service-to-service API for the orchestrator (Airflow): queue a job, then watch it to completion.

Airflow owns *when* and *in what order* stages run, with retries, backfills and run history. The engine owns
*how*: Airflow never imports pipeline code, it queues jobs here and the engine workers claim them from the same
Postgres queue the console uses. Either side can be scaled or replaced without touching the other.

Authenticated with a shared service token (``PDR_SERVICE_TOKEN``) rather than a console session, because the
caller is a machine. With no token configured these routes are switched off.
"""

import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from propdocs_api.schemas.dto import JobOut
from propdocs_core.config import SETTINGS
from propdocs_core.constants import JobKind
from propdocs_core.db import get_session
from propdocs_core.jobs import enqueue_job
from propdocs_core.models import Job


def require_service_token(authorization: str = Header(default="")) -> None:
    """Accept only ``Authorization: Bearer <PDR_SERVICE_TOKEN>``; compare in constant time."""
    expected = SETTINGS.SERVICE_TOKEN
    if not expected:
        raise HTTPException(503, "internal API is disabled: set PDR_SERVICE_TOKEN")
    supplied = authorization.removeprefix("Bearer ").strip()
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(401, "invalid service token")


ROUTER = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(require_service_token)])


@ROUTER.post("/jobs/{kind}", response_model=JobOut, status_code=201)
def queue_job(kind: str, session: Session = Depends(get_session)) -> JobOut:
    """Queue one stage (INGEST, RESOLVE, PIPELINE, TRAIN or QUALITY) for the engine workers."""
    try:
        job_kind = JobKind(kind.upper())
    except ValueError as exc:
        raise HTTPException(400, f"unknown job kind {kind}") from exc
    return JobOut.model_validate(session.get(Job, enqueue_job(job_kind)))


@ROUTER.get("/jobs/{job_id}", response_model=JobOut)
def job_status(job_id: int, session: Session = Depends(get_session)) -> JobOut:
    """Current state of a job, with its structured result once it has finished."""
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "job not found")
    return JobOut.model_validate(job)
