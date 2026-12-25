"""The engine's own timetable, and the hourly tidy-up. Any number of workers share one clock: the database.

Each worker asks "is it time?", but the answer comes from the last scheduled run on record, and starting one is guarded
by a lock. Ten workers therefore start as many runs as one does."""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.constants import (
    ENGINE_ACTOR,
    EnquiryStatus,
    JobKind,
    JobStatus,
    Pipeline,
    PlatformAction,
    RunTrigger,
)
from propdocs_core.db import ENGINE, session_scope
from propdocs_core.jobs import start_if_idle
from propdocs_core.models import (
    ConnectorCall,
    EngineHeartbeat,
    Enquiry,
    IdempotencyKey,
    Job,
    PlatformEvent,
    Run,
    UserSession,
)

LOG = logging.getLogger(__name__)
LEARNING_EVERY = {"daily": timedelta(days=1), "weekly": timedelta(days=7), "monthly": timedelta(days=30)}
TIDY_LOCK_KEY = 7_233_046
BATCH = 5_000
FORGET_WORKER_AFTER = timedelta(days=2)  # autoscaling leaves a heartbeat row per pod that ever ran
KEEP_SESSIONS = timedelta(days=30)


def _last_scheduled(session: Session, pipeline: Pipeline) -> datetime | None:
    last = session.scalar(select(func.max(Run.created_at)).where(Run.pipeline == pipeline,
                                                                 Run.trigger == RunTrigger.SCHEDULE))
    return last.replace(tzinfo=UTC) if last is not None and last.tzinfo is None else last


def start_what_is_due(worker_started: datetime) -> list[int]:
    """Queue the runs whose time has come. A new installation waits one interval, as a restarted one does not."""
    if SETTINGS.SCHEDULER == "airflow":
        return []  # Airflow owns the schedule; the engine only executes
    plan = {Pipeline.DOCUMENTS: (JobKind.PIPELINE, timedelta(seconds=SETTINGS.SYNC_INTERVAL_SECONDS)),
            Pipeline.LEARNING: (JobKind.TRAIN, LEARNING_EVERY.get(SETTINGS.LEARNING_SCHEDULE, timedelta()))}
    started = []
    for pipeline, (kind, interval) in plan.items():
        if not interval:
            continue

        def due(session: Session, pipeline: Pipeline = pipeline, interval: timedelta = interval) -> bool:
            return datetime.now(UTC) - (_last_scheduled(session, pipeline) or worker_started) >= interval

        with session_scope() as session:
            if not due(session):
                continue
        job_id = start_if_idle(kind, pipeline, RunTrigger.SCHEDULE, still_wanted=due)
        if job_id is not None:
            LOG.info("scheduled %s run: queued job %s", pipeline, job_id)
            started.append(job_id)
    return started


def _delete_in_batches(session: Session, model: type, *where) -> int:  # noqa: ANN002
    key, gone = next(iter(model.__table__.primary_key)), 0
    while True:
        oldest = select(key).where(*where).limit(BATCH)
        count = session.execute(delete(model).where(key.in_(oldest)).execution_options(
            synchronize_session=False)).rowcount
        session.commit()
        gone += count
        if count < BATCH:
            return gone


def _rules(now: datetime) -> list[tuple[str, type, tuple]]:
    """What may go: a name for the log, the table, and the condition."""
    rules: list[tuple[str, type, tuple]] = [
        ("idempotency keys", IdempotencyKey, (IdempotencyKey.expires_at < now,)),
        ("sessions", UserSession, (UserSession.expires_at < now - KEEP_SESSIONS,)),
        ("workers", EngineHeartbeat, (EngineHeartbeat.last_seen_at < now - FORGET_WORKER_AFTER,))]
    if days := SETTINGS.KEEP_CONNECTOR_CALLS_DAYS:
        rules.append(("connector calls", ConnectorCall, (ConnectorCall.created_at < now - timedelta(days=days),)))
    if days := SETTINGS.KEEP_RUNS_DAYS:
        limit = now - timedelta(days=days)
        finished = Job.status.in_((JobStatus.SUCCEEDED, JobStatus.FAILED))
        rules += [("jobs", Job, (Job.created_at < limit, finished)),
                  ("runs", Run, (Run.created_at < limit, ~select(Job.id).where(Job.run_id == Run.id).exists()))]
    if days := SETTINGS.KEEP_CLOSED_ENQUIRIES_DAYS:
        rules.append(("closed enquiries", Enquiry, (Enquiry.status == EnquiryStatus.CLOSED,
                                                    Enquiry.updated_at < now - timedelta(days=days))))
    return rules


def tidy_up() -> dict[str, int]:
    """Remove operational records past their keeping time. Decisions, documents and the histories are never touched."""
    removed: dict[str, int] = {}
    with ENGINE.begin() as guard:  # its own connection: the lock must outlive the commits below
        if ENGINE.dialect.name == "postgresql" and not guard.scalar(
                text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": TIDY_LOCK_KEY}):
            return {}  # another worker is on it
        with session_scope() as session:
            for name, model, where in _rules(datetime.now(UTC)):
                if count := _delete_in_batches(session, model, *where):
                    removed[name] = count
            if "closed enquiries" in removed:
                session.add(PlatformEvent(action=PlatformAction.ENQUIRY_UPDATED, actor=ENGINE_ACTOR, target="retention",
                                          detail=f"{removed['closed enquiries']} closed enquiries deleted"))
    if removed:
        LOG.info("tidied up", extra={"fields": {"removed": removed}})
    return removed
