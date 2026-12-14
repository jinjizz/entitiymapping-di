"""Execute one queued job: the pipeline stages it names, with live progress on the JOBS row."""

import logging
from datetime import UTC, datetime

from propdocs_core.constants import JobKind, JobStatus
from propdocs_core.db import session_scope
from propdocs_core.models import Job
from propdocs_core.search import request_reindex
from propdocs_engine.pipeline.ingest import extract_new, sync_sources
from propdocs_engine.pipeline.resolve import resolve_pending

LOG = logging.getLogger(__name__)


def _update(job_id: int, **fields: object) -> None:
    with session_scope() as session:
        job = session.get(Job, job_id)
        for key, value in fields.items():
            setattr(job, key, value)


def run_job(job_id: int, kind: JobKind) -> None:
    """Run a job to completion and record the outcome. Never raises: failures are stored on the job.

    Args:
        job_id: The JOBS row to report progress and results on (already claimed as RUNNING).
        kind: INGEST (sync + extract), RESOLVE (second pass over the open queue) or PIPELINE (both).
    """
    _update(job_id, status=JobStatus.RUNNING)

    def progress(done: int, total: int) -> None:
        _update(job_id, done=done, total=total)

    try:
        with session_scope() as session:
            errors, message = 0, []
            if kind in (JobKind.INGEST, JobKind.PIPELINE):
                seen = sync_sources(session)
                processed, errors = extract_new(session, progress)
                message.append(f"synced {seen}, extracted {processed}, errors {errors}")
            if kind in (JobKind.RESOLVE, JobKind.PIPELINE):
                outcome = resolve_pending(session, progress, open_queue=kind == JobKind.RESOLVE)
                message.append(f"resolved {outcome['resolved']}, cleared {outcome['cleared_from_queue']} from queue")
        request_reindex()  # publication may have changed; the search projection follows the database
        _update(job_id, status=JobStatus.SUCCEEDED, errors=errors, message="; ".join(message),
                finished_at=datetime.now(UTC))
        LOG.info("job %s (%s) succeeded: %s", job_id, kind, "; ".join(message))
    except Exception as exc:
        LOG.exception("job %s (%s) failed", job_id, kind)
        _update(job_id, status=JobStatus.FAILED, message=str(exc)[:400], finished_at=datetime.now(UTC))
