"""Console API for how matching behaves: editable settings, the learned-matcher registry, quality results.

Everything here is written for an administrator, not a data scientist: settings come with plain labels and
ranges, the registry says in words which matcher is live and how it did on documents it never saw, and a
rollback to the rule matcher is one call. Every change is recorded in the change log.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import desc, select, update
from sqlalchemy.orm import Session

from propdocs_api.identity.session import console_actor
from propdocs_api.identity.store import record
from propdocs_core import runtime, spot_checks
from propdocs_core.constants import RULES_VERSION, JobKind, JobStatus, PlatformAction
from propdocs_core.db import get_session
from propdocs_core.jobs import enqueue_job
from propdocs_core.models import Job, MatchModel

ROUTER = APIRouter(prefix="/api/admin/matching", tags=["admin-matching"])


class SettingsIn(BaseModel):
    values: dict[str, float | int | None]


def _model_out(row: MatchModel) -> dict:
    metrics = row.metrics or {}
    challenger = metrics.get("challenger") or {}
    holdout = challenger.get("holdout") or {}
    champion = (metrics.get("champion") or {}).get("holdout") or {}
    return {
        "version": row.version, "kind": row.kind, "is_active": row.is_active, "trained_at": row.trained_at,
        "trained_by": row.trained_by, "label_source": metrics.get("label_source"),
        "promoted": metrics.get("promoted", False), "threshold": challenger.get("recommended_threshold"),
        "holdout": holdout or None, "baseline": champion or None, "baseline_version": metrics.get("champion", {})
        .get("version"), "training": (row.params or {}).get("trained_on", {}),
    }


@ROUTER.get("/settings")
def get_settings(session: Session = Depends(get_session)) -> dict:
    """Editable behaviour settings with defaults and help text, plus read-only infrastructure."""
    return runtime.describe(session)


@ROUTER.put("/settings")
def put_settings(body: SettingsIn, session: Session = Depends(get_session),
                 actor: str = Depends(console_actor)) -> dict:
    """Change or reset (null) settings. Takes effect on the engine's next job, no restart."""
    try:
        runtime.save(session, body.values, actor)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    detail = ", ".join(f"{k}={'default' if v is None else v}" for k, v in body.values.items())
    record(session, PlatformAction.SETTINGS_UPDATED, actor, "matching", detail)
    session.commit()
    return runtime.describe(session)


@ROUTER.get("/models")
def list_models(session: Session = Depends(get_session)) -> dict:
    """The live matcher and every trained model, newest first."""
    rows = session.scalars(select(MatchModel).order_by(desc(MatchModel.trained_at)).limit(20)).all()
    active = next((r for r in rows if r.is_active), None)
    training = session.scalar(select(Job).where(Job.kind == JobKind.TRAIN,
                                                Job.status.in_((JobStatus.QUEUED, JobStatus.RUNNING))).limit(1))
    return {"live": active.version if active else RULES_VERSION, "training": training is not None,
            "models": [_model_out(r) for r in rows]}


@ROUTER.post("/models/train", status_code=202)
def train(session: Session = Depends(get_session), actor: str = Depends(console_actor)) -> dict:
    """Queue a retrain. The new model goes live only if it beats the current matcher on unseen documents."""
    job_id = enqueue_job(JobKind.TRAIN)
    record(session, PlatformAction.MODEL_TRAINING_STARTED, actor, "matcher", f"job {job_id}")
    session.commit()
    return {"job_id": job_id}


@ROUTER.post("/models/{version}/activate")
def activate(version: str, session: Session = Depends(get_session), actor: str = Depends(console_actor)) -> dict:
    """Make a model live, or pass ``RULES_VERSION`` to go back to the rule matcher. Re-scores the open queue."""
    if version != RULES_VERSION and session.scalar(select(MatchModel).where(MatchModel.version == version)) is None:
        raise HTTPException(404, "model not found")
    session.execute(update(MatchModel).values(is_active=False))
    if version != RULES_VERSION:
        session.execute(update(MatchModel).where(MatchModel.version == version).values(is_active=True))
    record(session, PlatformAction.MATCHER_CHANGED, actor, "matcher", version)
    session.commit()
    job_id = enqueue_job(JobKind.RESOLVE)  # the open queue is re-scored by the matcher now live
    return {"live": version, "rescore_job_id": job_id}


@ROUTER.get("/accuracy")
def measured_accuracy(session: Session = Depends(get_session)) -> dict:
    """How often automatic filing was right on real documents, from the random sample people double-check."""
    return spot_checks.summary(session)


@ROUTER.get("/quality")
def latest_quality(session: Session = Depends(get_session)) -> dict:
    """The most recent finished data-quality run."""
    job = session.scalar(select(Job).where(Job.kind == JobKind.QUALITY, Job.result.is_not(None))
                         .order_by(desc(Job.id)).limit(1))
    return {"job_id": job.id, "finished_at": job.finished_at, "status": job.status, **job.result} if job else {
        "job_id": None, "checks": []}
