"""Claiming work: jobs and their parts, on leases, with fencing.

Postgres is the queue. ``FOR UPDATE SKIP LOCKED`` hands each row to one worker; a lease, renewed from a background
thread, says the worker is still alive; the attempt number is a fencing token, so a worker that stalled past its
lease and wakes up later cannot overwrite the result of the one that replaced it.
"""

import logging
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.constants import JobKind, JobStatus
from propdocs_core.db import ENGINE, session_scope
from propdocs_core.models import Job, JobPart

LOG = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
STOPPING = threading.Event()  # set once this process has been asked to stop


class HandedBackError(RuntimeError):
    """This worker is being stopped on purpose (a deploy, fewer workers). Another one carries on."""


class LostLeaseError(RuntimeError):
    """This worker was presumed dead and replaced. Its work is rolled back."""


@dataclass(frozen=True)
class Claim:
    """The right to work on one row until the lease ends. ``attempt`` is the fencing token."""

    id: int
    attempt: int


def _lease() -> datetime:
    return datetime.now(UTC) + timedelta(seconds=SETTINGS.JOB_LEASE_SECONDS)


def _claimable(model: type[Job] | type[JobPart]):  # noqa: ANN202  (SQLAlchemy condition)
    expired = or_(model.lease_until.is_(None), model.lease_until < datetime.now(UTC))
    return or_(model.status == JobStatus.QUEUED, and_(model.status == JobStatus.RUNNING, expired))


def _take(session: Session, model: type[Job] | type[JobPart], *where) -> Job | JobPart | None:  # noqa: ANN002
    """Lock the oldest claimable row and put it on a lease. Rows out of attempts are failed on the way."""
    while True:
        stmt = select(model).where(_claimable(model), *where).order_by(model.id).limit(1)
        if ENGINE.dialect.name == "postgresql":
            stmt = stmt.with_for_update(skip_locked=True)
        row = session.scalar(stmt)
        if row is None:
            return None
        if (row.attempts or 0) - (getattr(row, "handed_back", None) or 0) >= MAX_ATTEMPTS:
            row.status = JobStatus.FAILED
            reason = f"stopped after {MAX_ATTEMPTS} attempts: the worker kept disappearing"
            if isinstance(row, Job):
                row.message, row.finished_at = reason, datetime.now(UTC)
            else:
                row.error = reason
            session.flush()
            continue
        if row.status == JobStatus.RUNNING:
            LOG.warning("%s %s was abandoned by %s; taking it over", model.__tablename__, row.id, row.worker_id)
        row.status, row.lease_until, row.attempts = JobStatus.RUNNING, _lease(), (row.attempts or 0) + 1
        return row


def claim_job(worker_id: str) -> tuple[Claim, JobKind] | None:
    """The oldest queued or abandoned job, or None."""
    with session_scope() as session:
        job = _take(session, Job)
        if job is None:
            return None
        job.worker_id = worker_id
        return Claim(job.id, job.attempts), JobKind(job.kind)


def hand_back(claim: Claim) -> None:
    """Put a job back in the queue for the next worker, now rather than when the lease runs out.

    Not counted as a failed attempt: with workers coming and going all day, a long run would otherwise use up its
    three attempts without anything being wrong. The attempt number itself only ever goes up: it is the fence."""
    with session_scope() as session:
        session.execute(update(Job).where(Job.id == claim.id, Job.attempts == claim.attempt,
                                          Job.status == JobStatus.RUNNING)
                        .values(status=JobStatus.QUEUED, lease_until=None, worker_id=None,
                                handed_back=func.coalesce(Job.handed_back, 0) + 1))


def claim_part(worker_id: str, job_id: int | None = None) -> Claim | None:
    """The oldest part of one job, or of any running job when ``job_id`` is None."""
    with session_scope() as session:
        if job_id is None:
            scope = JobPart.job_id.in_(select(Job.id).where(Job.status == JobStatus.RUNNING))
        else:
            scope = JobPart.job_id == job_id
        part = _take(session, JobPart, scope)
        if part is None:
            return None
        part.worker_id = worker_id
        return Claim(part.id, part.attempts)


def close_part(session: Session, claim: Claim, result: dict) -> None:
    """Mark a part done inside the transaction that holds its results. Raises when it was taken over."""
    closed = session.execute(
        update(JobPart).where(JobPart.id == claim.id, JobPart.attempts == claim.attempt,
                              JobPart.status == JobStatus.RUNNING)
        .values(status=JobStatus.SUCCEEDED, result=result, lease_until=None))
    if closed.rowcount != 1:
        raise LostLeaseError(f"part {claim.id}, attempt {claim.attempt}")


@contextmanager
def keep_alive(model: type[Job] | type[JobPart], claim: Claim) -> Iterator[None]:
    """Renew a lease from a background thread for as long as the block runs."""
    stopped = threading.Event()

    def renew() -> None:
        while not stopped.wait(SETTINGS.JOB_LEASE_SECONDS / 3):
            try:
                with session_scope() as session:
                    session.execute(update(model).where(model.id == claim.id, model.attempts == claim.attempt)
                                    .values(lease_until=_lease()))
            except Exception:  # noqa: BLE001  (a missed renewal is retried; the lease covers three of them)
                LOG.warning("could not renew the lease on %s %s", model.__tablename__, claim.id, exc_info=True)

    thread = threading.Thread(target=renew, name=f"lease-{model.__tablename__}-{claim.id}", daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopped.set()
        thread.join()
