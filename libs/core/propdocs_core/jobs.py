"""The job queue contract: the API and the schedulers enqueue, the engine claims and runs.

The queue is the JOBS table. Producers only ever insert QUEUED rows, so the API never needs
engine code, and any number of engine workers can consume the same queue.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_core.constants import JobKind, JobStatus, Pipeline, RunTrigger
from propdocs_core.db import session_scope
from propdocs_core.models import Job, Run

ACTIVE = (JobStatus.QUEUED, JobStatus.RUNNING)


def pipeline_of(kind: JobKind) -> Pipeline:
    """Which history a job on its own belongs to."""
    return Pipeline.LEARNING if kind == JobKind.TRAIN else Pipeline.DOCUMENTS


def open_run(session: Session, pipeline: Pipeline, trigger: RunTrigger, key: str | None = None,
             started_by: str | None = None) -> Run:
    """The run with this key, or a new one. Every step of an Airflow run passes the same key."""
    run = session.scalar(select(Run).where(Run.key == key)) if key else None
    if run is None:
        run = Run(pipeline=pipeline, key=key, trigger=trigger, started_by=started_by or None)
        session.add(run)
        session.flush()
    return run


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
