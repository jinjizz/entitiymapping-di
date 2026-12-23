"""The Runs page: the schedule, every run in plain words, run now, pause.

Works the same whoever keeps the schedule. With Airflow, "Run now" and "Pause" go to Airflow. Without it, or while
it is down or paused, "Run now" hands a whole run straight to the engine, so documents never wait for a scheduler.
"""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_api.identity.session import console_actor
from propdocs_api.identity.store import record
from propdocs_api.schemas.common import PageParams
from propdocs_api.services import airflow, runs
from propdocs_core.config import SETTINGS
from propdocs_core.constants import JobKind, JobStatus, Pipeline, PlatformAction, RunTrigger
from propdocs_core.db import get_session
from propdocs_core.jobs import ACTIVE, enqueue_job, open_run
from propdocs_core.models import EngineHeartbeat, Job, Run

ROUTER = APIRouter(prefix="/api/admin/runs", tags=["admin-runs"])

LABELS = {Pipeline.DOCUMENTS: "Documents", Pipeline.LEARNING: "Learning"}
WHOLE_JOB = {Pipeline.DOCUMENTS: JobKind.PIPELINE, Pipeline.LEARNING: JobKind.TRAIN}
# Cron as people say it; anything unlisted is shown as written.
SCHEDULE_WORDS = {
    "*/5 * * * *": "every 5 minutes", "*/10 * * * *": "every 10 minutes", "*/15 * * * *": "every 15 minutes",
    "*/30 * * * *": "every 30 minutes", "0 * * * *": "every hour", "0 */6 * * *": "every 6 hours",
    "0 0 * * *": "every night at midnight", "0 0 * * 0": "every Sunday at midnight",
    "0 0 1 * *": "on the first of every month", "@hourly": "every hour", "@daily": "every night at midnight",
    "@weekly": "every Sunday at midnight", "@monthly": "on the first of every month",
}


class PauseIn(BaseModel):
    paused: bool


def _words(cron: str | None) -> str | None:
    return SCHEDULE_WORDS.get(cron or "", cron)


def _every(seconds: int) -> str:
    minutes = max(1, round(seconds / 60))
    if minutes % 60 == 0:
        return "every hour" if minutes == 60 else f"every {minutes // 60} hours"
    return "every minute" if minutes == 1 else f"every {minutes} minutes"


def _workers_online(session: Session) -> int:
    alive_since = datetime.now(UTC) - timedelta(seconds=SETTINGS.ENGINE_HEARTBEAT_STALE_SECONDS)
    seen = session.scalars(select(EngineHeartbeat.last_seen_at)).all()
    return sum((s if s.tzinfo else s.replace(tzinfo=UTC)) > alive_since for s in seen)


def _engine_schedule(session: Session) -> dict:
    """The engine's own timer: documents on an interval, learning only when someone asks."""
    interval = SETTINGS.SYNC_INTERVAL_SECONDS
    last = session.scalar(select(Run.created_at).where(Run.pipeline == Pipeline.DOCUMENTS,
                                                       Run.trigger == RunTrigger.SCHEDULE).order_by(Run.id.desc()))
    due = (last if last.tzinfo else last.replace(tzinfo=UTC)) + timedelta(seconds=interval) if last else None
    return {Pipeline.DOCUMENTS: {"schedule": _every(interval) if interval > 0 else None, "paused": None,
                                 "next_run": due if due and interval > 0 and due > datetime.now(UTC) else None},
            Pipeline.LEARNING: {"schedule": None, "paused": None, "next_run": None}}


def _airflow_schedule(session: Session) -> tuple[dict, str | None]:
    """What Airflow has planned, and a sentence when its latest run never reached us."""
    found = {d["dag_id"]: d for d in airflow.call("/dags", limit=100).get("dags", [])}
    schedule = {p: {"schedule": _words(found.get(dag, {}).get("timetable_summary")),
                    "paused": found.get(dag, {}).get("is_paused"),
                    "next_run": found.get(dag, {}).get("next_dagrun_run_after")} for p, dag in runs.DAGS.items()}
    if any(dag not in found for dag in runs.DAGS.values()):
        return schedule, "Airflow has not loaded the PropDocs pipelines yet. This takes a minute after a start."
    dag = runs.DAGS[Pipeline.DOCUMENTS]
    latest = next(iter(airflow.recent_runs(dag)), None)
    if latest and latest.get("state") == "failed":
        key = f"{dag}/{latest['dag_run_id']}"
        reached = session.scalar(select(Job.id).join(Run, Run.id == Job.run_id).where(Run.key == key).limit(1))
        if reached is None:
            return schedule, ("Airflow's last run failed before it reached PropDocs. Check that PDR_SERVICE_TOKEN is "
                              "the same for both, then open Airflow and read the log of the first task.")
    return schedule, None


@ROUTER.get("/schedule")
def schedule(session: Session = Depends(get_session)) -> dict:
    """Who keeps the schedule, when each pipeline runs next, and anything in the way."""
    by_airflow, problem = airflow.is_scheduler(), None
    planned = None
    if by_airflow:
        try:
            planned, problem = _airflow_schedule(session)
        except airflow.AirflowError as exc:
            problem = f"{exc} Scheduled runs are on hold. You can still run now: the engine does the work."
    if planned is None:
        planned = _engine_schedule(session)
        if by_airflow:
            planned = {p: {"schedule": None, "paused": None, "next_run": None} for p in planned}
    workers = _workers_online(session)
    if workers == 0:
        problem = "No engine worker is online, so nothing can run. Start the engine service."
    return {"scheduler": "airflow" if by_airflow else "engine", "workers": workers, "problem": problem,
            "url": SETTINGS.AIRFLOW_PUBLIC_URL if by_airflow else None,
            "pipelines": [{"key": p, "label": LABELS[p], **planned[p]} for p in Pipeline]}


def _airflow_states(pipeline: Pipeline) -> dict[str, str]:
    """Airflow's word for its recent runs, by our run key. Empty when it is not there or does not answer."""
    if not airflow.is_scheduler():
        return {}
    dag = runs.DAGS[pipeline]
    try:
        return {f"{dag}/{r['dag_run_id']}": r.get("state") for r in airflow.recent_runs(dag)}
    except airflow.AirflowError:
        return {}


@ROUTER.get("")
def list_runs(pipeline: Pipeline = Pipeline.DOCUMENTS, hide_quiet: bool = False, params: PageParams = Depends(),
              session: Session = Depends(get_session)) -> dict:
    """One page of runs, newest first, each with its steps. ``hide_quiet`` leaves out those that found nothing."""
    return runs.page_of_runs(session, pipeline, params, _airflow_states(pipeline), hide_quiet)


def _start_in_airflow(session: Session, pipeline: Pipeline, actor: str) -> bool:
    """Ask Airflow for a run. False when the engine should do it instead: Airflow is absent, down or paused."""
    if not airflow.is_scheduler():
        return False
    dag = runs.DAGS[pipeline]
    try:
        if airflow.call(f"/dags/{dag}").get("is_paused"):
            return False  # Airflow would accept the run and leave it queued until the schedule is resumed
        run_id = f"console__{datetime.now(UTC).isoformat()}"
        run = open_run(session, pipeline, RunTrigger.PERSON, f"{dag}/{run_id}", actor)
        session.commit()  # before Airflow knows: its first step may report back within the second
        try:
            airflow.call(f"/dags/{dag}/dagRuns", method="POST", json={
                "logical_date": None, "dag_run_id": run_id, "note": f"started by {actor or 'the console'}"})
        except airflow.AirflowError:
            session.delete(run)
            session.commit()
            raise
    except airflow.AirflowError:
        return False
    return True


@ROUTER.post("/{pipeline}", status_code=202)
def run_now(pipeline: Pipeline, session: Session = Depends(get_session),
            actor: str = Depends(console_actor)) -> dict:
    """Start a run now. Refused while one is going, because it would find the same files."""
    going = session.scalar(select(Job.id).join(Run, Run.id == Job.run_id).where(
        Run.pipeline == pipeline, Job.status.in_(ACTIVE)).limit(1))
    if going is not None:
        raise HTTPException(409, "A run is already going. It will pick up everything that is new.")
    by = "airflow" if _start_in_airflow(session, pipeline, actor) else "engine"
    if by == "engine":
        enqueue_job(WHOLE_JOB[pipeline], started_by=actor, pipeline=pipeline)
    record(session, PlatformAction.SETTINGS_UPDATED, actor, f"{LABELS[pipeline]} run", "started from the console")
    session.commit()
    airflow.forget()
    return {"status": JobStatus.QUEUED, "by": by}


@ROUTER.post("/{pipeline}/pause")
def pause(pipeline: Pipeline, body: PauseIn, session: Session = Depends(get_session),
          actor: str = Depends(console_actor)) -> dict:
    """Pause or resume a schedule. A run already going finishes; nothing new starts by itself while paused."""
    if not airflow.is_scheduler():
        raise HTTPException(409, "The engine keeps this schedule. Change it under Settings, Configuration.")
    try:
        result = airflow.call(f"/dags/{runs.DAGS[pipeline]}", method="PATCH", json={"is_paused": body.paused},
                              update_mask="is_paused")
    except airflow.AirflowError as exc:
        raise HTTPException(502, str(exc)) from exc
    record(session, PlatformAction.SETTINGS_UPDATED, actor, f"{LABELS[pipeline]} schedule",
           "paused" if body.paused else "resumed")
    session.commit()
    return {"key": pipeline, "paused": result.get("is_paused")}
