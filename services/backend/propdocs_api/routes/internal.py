"""Service-to-service API for the orchestrator (Airflow): queue a job, then watch it to completion.

Airflow owns *when* and *in what order* stages run, with retries, backfills and run history. The engine owns
*how*: Airflow never imports pipeline code, it queues jobs here and the engine workers claim them from the same
Postgres queue the console uses. Either side can be scaled or replaced without touching the other.

Authenticated with a shared service token (``PDR_SERVICE_TOKEN``) rather than a console session, because the
caller is a machine. With no token configured these routes are switched off.
"""

import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from propdocs_api.schemas.dto import JobOut
from propdocs_api.services.runs import DAGS
from propdocs_core import runtime
from propdocs_core.config import SETTINGS
from propdocs_core.constants import JobKind, RunTrigger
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


class StepIn(BaseModel):
    """Which run of which DAG the job is a step of. Optional: an older DAG that sends nothing still works."""

    dag_id: str = Field(default="", max_length=100)
    run_id: str = Field(default="", max_length=190)
    scheduled: bool = True


@ROUTER.post("/jobs/{kind}", response_model=JobOut, status_code=201)
def queue_job(kind: str, step: StepIn | None = None, session: Session = Depends(get_session)) -> JobOut:
    """Queue one stage (INGEST, RESOLVE, PIPELINE, TRAIN, QUALITY or CATALOG) for the engine workers.

    Safe to repeat for the same run: while that step is still going, the same job comes back."""
    try:
        job_kind = JobKind(kind.upper())
    except ValueError as exc:
        raise HTTPException(400, f"unknown job kind {kind}") from exc
    trigger = RunTrigger.PERSON if step and not step.scheduled else RunTrigger.SCHEDULE
    pipeline = next((p for p, dag in DAGS.items() if step and dag == step.dag_id), None)
    key = f"{step.dag_id}/{step.run_id}" if pipeline and step.run_id else None
    return JobOut.model_validate(session.get(Job, enqueue_job(job_kind, trigger, run_key=key, pipeline=pipeline)))


@ROUTER.get("/airflow")
def airflow_configuration(session: Session = Depends(get_session)) -> dict:
    """What the Airflow that comes with PropDocs should look like, from the console's configuration.

    ``open`` means no password, which only a demo may have. Airflow asks every few seconds (supervise.py)."""
    runtime.apply(session, force=True)
    return {"user": SETTINGS.AIRFLOW_USER, "password": SETTINGS.AIRFLOW_PASSWORD,
            "open": not SETTINGS.AIRFLOW_PASSWORD and SETTINGS.ENVIRONMENT != "production",
            "pipeline_minutes": SETTINGS.SYNC_INTERVAL_SECONDS // 60, "learning": SETTINGS.LEARNING_SCHEDULE}


@ROUTER.get("/jobs/{job_id}", response_model=JobOut)
def job_status(job_id: int, session: Session = Depends(get_session)) -> JobOut:
    """Current state of a job, with its structured result once it has finished."""
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "job not found")
    return JobOut.model_validate(job)
