"""The job queue contract: the API enqueues, the engine claims and runs.

The queue is the JOBS table. Producers only ever insert QUEUED rows, so the API never needs
engine code, and any number of engine workers can consume the same queue.
"""

from propdocs_core.constants import JobKind, JobStatus
from propdocs_core.db import session_scope
from propdocs_core.models import Job


def enqueue_job(kind: JobKind) -> int:
    """Queue a pipeline job and return its id. The engine picks it up on its next poll.

    Args:
        kind: Which pipeline stages to run (INGEST, RESOLVE or PIPELINE).

    Returns:
        The id of the new QUEUED job.
    """
    with session_scope() as session:
        job = Job(kind=kind, status=JobStatus.QUEUED)
        session.add(job)
        session.flush()
        return job.id
