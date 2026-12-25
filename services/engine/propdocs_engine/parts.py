"""Splitting a job's documents into parts and working through them with whoever is free.

The worker that owns the job cuts the list, works on parts itself, and waits for the ones other workers hold. An
idle worker picks up parts of any running job. Small jobs skip all of this and run in one go.
"""

import logging
import time
from collections import Counter
from collections.abc import Callable, Sequence

from sqlalchemy import delete, func, select

from propdocs_core.config import SETTINGS
from propdocs_core.constants import JobStatus
from propdocs_core.db import session_scope
from propdocs_core.models import JobPart
from propdocs_engine import queue
from propdocs_engine.pipeline import ingest, resolve

LOG = logging.getLogger(__name__)
WAIT_SECONDS = 0.5
OPEN = (JobStatus.QUEUED, JobStatus.RUNNING)
Progress = Callable[[int, int], None]

# stage -> function(session, document ids, job id, options) returning counts. Each must be safe to run twice.
STAGES = {"EXTRACT": ingest.extract_batch, "RESOLVE": resolve.resolve_batch}


class PartsFailedError(RuntimeError):
    """Some parts could not be finished after every attempt."""


def run_part(claim: queue.Claim) -> None:
    """Do one part and close it in the same transaction. A failure puts it back until its attempts run out."""
    try:
        with queue.keep_alive(JobPart, claim), session_scope() as session:
            part = session.get(JobPart, claim.id)
            counts = STAGES[part.stage](session, part.document_ids, part.job_id, part.options)
            queue.close_part(session, claim, counts)
    except queue.LostLeaseError as exc:
        LOG.warning("result discarded, another worker has taken over: %s", exc)
    except Exception as exc:  # noqa: BLE001  (recorded on the part; retried by whoever claims it next)
        LOG.exception("part %s failed (attempt %s)", claim.id, claim.attempt)
        with session_scope() as session:
            part = session.get(JobPart, claim.id)
            if part.attempts == claim.attempt and part.status == JobStatus.RUNNING:
                part.error, part.lease_until = str(exc)[:400], None
                part.status = JobStatus.FAILED if claim.attempt >= queue.MAX_ATTEMPTS else JobStatus.QUEUED


def _cut(job_id: int, stage: str, ids: Sequence[int], options: dict) -> None:
    """Write the parts. A job taken over from a dead worker starts its stage again with fresh parts."""
    size = SETTINGS.JOB_PART_SIZE
    with session_scope() as session:
        session.execute(delete(JobPart).where(JobPart.job_id == job_id))
        session.add_all(JobPart(job_id=job_id, stage=stage, options=options, document_ids=list(ids[i:i + size]))
                        for i in range(0, len(ids), size))


def run_in_parts(job_id: int, worker_id: str, stage: str, ids: Sequence[int], options: dict | None = None,
                 progress: Progress | None = None) -> Counter:
    """Process ``ids`` through a stage, sharing the work. Returns the summed counts."""
    options, totals = options or {}, Counter()
    if len(ids) <= SETTINGS.JOB_PART_SIZE:
        with session_scope() as session:
            totals.update(STAGES[stage](session, ids, job_id, options))
        if progress:
            progress(len(ids), len(ids))
        return totals

    _cut(job_id, stage, ids, options)
    while True:
        claim = queue.claim_part(worker_id, job_id)
        if claim is not None:
            run_part(claim)
        if queue.STOPPING.is_set():
            raise queue.HandedBackError(f"job {job_id}")
        with session_scope() as session:
            by_status = dict(session.execute(select(JobPart.status, func.count()).where(JobPart.job_id == job_id)
                                             .group_by(JobPart.status)).all())
        finished = sum(n for status, n in by_status.items() if status not in OPEN)
        if progress:
            progress(min(finished * SETTINGS.JOB_PART_SIZE, len(ids)), len(ids))
        if not any(by_status.get(status) for status in OPEN):
            break
        if claim is None:
            time.sleep(WAIT_SECONDS)  # the rest are with other workers; an abandoned one becomes claimable

    with session_scope() as session:
        parts = session.scalars(select(JobPart).where(JobPart.job_id == job_id)).all()
        failed = [p for p in parts if p.status == JobStatus.FAILED]
        for part in parts:
            totals.update(part.result or {})
        if not failed:
            session.execute(delete(JobPart).where(JobPart.job_id == job_id))
    if failed:
        raise PartsFailedError(f"{len(failed)} of {len(parts)} parts failed; first error: {failed[0].error}")
    return totals
