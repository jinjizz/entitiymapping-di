"""The job queue contract: the API and the schedulers enqueue, the engine claims and runs.

The queue is the JOBS table. Producers only ever insert QUEUED rows, so the API never needs
engine code, and any number of engine workers can consume the same queue.
"""

from collections.abc import Callable

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from propdocs_core.constants import JobKind, JobStatus, Pipeline, RunTrigger
from propdocs_core.db import session_scope
from propdocs_core.models import Job, Run

ACTIVE = (JobStatus.QUEUED, JobStatus.RUNNING)
START_LOCK_KEY = 7_233_047


def pipeline_of(kind: JobKind) -> Pipeline:
    """Which history a job on its own belongs to."""
    return Pipeline.LEARNING if kind == JobKind.TRAIN else Pipeline.DOCUMENTS


def open_run(session: Session, pipeline: Pipeline, trigger: RunTrigger, key: str | None = None,
             started_by: str | None = None) -> Run:
    """The run with this key, or a new one. Every step of an Airflow run passes the same key.

    The row stays locked until the caller commits, so two requests for the same step are answered one by one."""
    same = select(Run).where(Run.key == key).with_for_update()
    run = session.scalar(same) if key else None
    if run is not None:
        return run
    run = Run(pipeline=pipeline, key=key, trigger=trigger, started_by=started_by or None)
    try:
        with session.begin_nested():
            session.add(run)
    except IntegrityError:  # another request made it between our look and our insert
        return session.scalars(same).one()
    return run


def start_if_idle(kind: JobKind, pipeline: Pipeline, trigger: RunTrigger, started_by: str | None = None,
                  still_wanted: Callable[[Session], bool] = lambda _: True) -> int | None:
    """Queue a whole run unless one of this pipeline is going. Returns its job id, or None.

    Whoever asks at the same moment (ten workers, two people) waits for the first to be done looking and starting."""
    with session_scope() as session:
        if session.get_bind().dialect.name == "postgresql":
            session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": START_LOCK_KEY})
        going = session.scalar(select(Job.id).join(Run, Run.id == Job.run_id).where(
            Run.pipeline == pipeline, Job.status.in_(ACTIVE)).limit(1))
        if going is not None or not still_wanted(session):
            return None
        job = Job(kind=kind, status=JobStatus.QUEUED, run_id=open_run(session, pipeline, trigger, None, started_by).id)
        session.add(job)
        session.flush()
        return job.id


def enqueue_job(kind: JobKind, trigger: RunTrigger = RunTrigger.PERSON, started_by: str | None = None,
                run_key: str | None = None, pipeline: Pipeline | None = None) -> int:
    """Queue a job and return its id. The engine picks it up on its next poll.

    Args:
        kind: What to do. PIPELINE is every step in one job.
        trigger: Whether the schedule or a person asked for it.
        started_by: Who, when it was a person.
        run_key: The scheduler's name for the run this job is a step of. If the same step of the same run is
            already queued or running, its id is returned instead: a scheduler that lost track and tries again
            joins the work in progress rather than starting it twice.
        pipeline: Which history the run belongs to; worked out from ``kind`` when left out.

    Returns:
        The id of the job to wait for.
    """
    with session_scope() as session:
        run = open_run(session, pipeline or pipeline_of(kind), trigger, run_key, started_by)
        if run_key:
            going = session.scalar(select(Job.id).where(Job.run_id == run.id, Job.kind == kind,
                                                        Job.status.in_(ACTIVE)).limit(1))
            if going is not None:
                return going
        job = Job(kind=kind, status=JobStatus.QUEUED, run_id=run.id)
        session.add(job)
        session.flush()
        return job.id
