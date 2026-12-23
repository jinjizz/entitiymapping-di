"""The queue's promises: no job lost, none done twice, and work shared between workers that may die."""

import os
import signal
import subprocess
import sys
import time
from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from propdocs_core.config import SETTINGS
from propdocs_core.constants import AuditAction, DocStatus, JobKind, JobStatus
from propdocs_core.db import init_db, session_scope
from propdocs_core.jobs import enqueue_job
from propdocs_core.models import AuditLog, Document, Job, JobPart
from propdocs_engine import queue
from propdocs_engine.parts import run_in_parts, run_part

POSTGRES = SETTINGS.DATABASE_URL.startswith("postgresql")


@pytest.fixture(scope="module", autouse=True)
def seeded():
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    yield
    seed_all()
    run_pipeline()


def _expire(model, row_id: int) -> None:
    with session_scope() as session:
        session.get(model, row_id).lease_until = datetime.now(UTC) - timedelta(seconds=1)


def test_an_abandoned_job_is_taken_over_then_given_up() -> None:
    init_db()
    while queue.claim_job("drain"):
        pass
    job_id = enqueue_job(JobKind.CATALOG)
    for attempt in range(1, queue.MAX_ATTEMPTS + 1):
        claim, _ = queue.claim_job(f"worker-{attempt}")
        assert claim == queue.Claim(job_id, attempt)
        assert queue.claim_job("other") is None  # held: nobody else gets it
        _expire(Job, job_id)
    assert queue.claim_job("worker-last") is None
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert job.status == JobStatus.FAILED and "attempts" in job.message


def test_a_stalled_worker_cannot_overwrite_its_replacement() -> None:
    with session_scope() as session:
        job = Job(kind=JobKind.RESOLVE, status=JobStatus.RUNNING, lease_until=datetime.now(UTC) + timedelta(hours=1))
        session.add(job)
        session.flush()
        part = JobPart(job_id=job.id, stage="RESOLVE", document_ids=[])
        session.add(part)
        session.flush()
        job_id, part_id = job.id, part.id
    stalled = queue.claim_part("stalled", job_id)
    _expire(JobPart, part_id)
    replacement = queue.claim_part("replacement", job_id)
    assert (stalled.attempt, replacement.attempt) == (1, 2)
    with pytest.raises(queue.LostLeaseError), session_scope() as session:
        queue.close_part(session, stalled, {"resolved": 99})
    run_part(replacement)
    with session_scope() as session:
        assert session.get(JobPart, part_id).status == JobStatus.SUCCEEDED
        session.get(Job, job_id).status = JobStatus.SUCCEEDED


def test_parts_cover_every_document_once(monkeypatch: pytest.MonkeyPatch) -> None:
    from propdocs_engine.pipeline.ingest import new_document_ids, sync_sources

    monkeypatch.setattr(SETTINGS, "JOB_PART_SIZE", 40)
    with session_scope() as session:
        seen = sync_sources(session).seen
        ids = new_document_ids(session)
        job = Job(kind=JobKind.INGEST, status=JobStatus.RUNNING)
        session.add(job)
        session.flush()
        job_id = job.id
    counts = run_in_parts(job_id, "solo", "EXTRACT", ids)
    assert counts["processed"] == seen == len(ids)
    with session_scope() as session:
        assert session.scalar(select(func.count()).select_from(JobPart).where(JobPart.job_id == job_id)) == 0
        session.get(Job, job_id).status = JobStatus.SUCCEEDED


@pytest.mark.skipif(not POSTGRES, reason="needs Postgres: SQLite has one writer (set PDR_DATABASE_URL)")
def test_workers_share_a_run_and_survive_a_kill() -> None:
    """Three real worker processes, one killed without warning half way: every document is decided exactly once."""
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    while queue.claim_job("drain"):
        pass
    env = {**os.environ, "PDR_JOB_PART_SIZE": "10", "PDR_JOB_LEASE_SECONDS": "3", "PDR_ENGINE_POLL_SECONDS": "0.1"}
    workers = [subprocess.Popen([sys.executable, "-m", "propdocs_engine"], env=env) for _ in range(3)]
    try:
        time.sleep(3)
        job_id = enqueue_job(JobKind.PIPELINE)
        helpers: Counter = Counter()
        killed, deadline = False, time.monotonic() + 90
        while time.monotonic() < deadline:
            with session_scope() as session:
                job = session.get(Job, job_id)
                status, owner = job.status, job.worker_id
                helpers.update(p for p in session.scalars(select(JobPart.worker_id)) if p)
            if not killed and owner and len(helpers) > 1:
                victim = next(w for w in workers if f"-{w.pid}-" in owner)  # the owner: the hardest one to lose
                os.kill(victim.pid, signal.SIGKILL)
                killed = True
            if status in (JobStatus.SUCCEEDED, JobStatus.FAILED):
                break
            time.sleep(0.05)
    finally:
        for worker in workers:
            worker.terminate()
        for worker in workers:
            worker.wait(timeout=30)
    assert killed and len(helpers) >= 2, helpers
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert job.status == JobStatus.SUCCEEDED, job.message
        assert job.attempts == 2
        waiting = select(func.count()).where(Document.status.in_((DocStatus.NEW, DocStatus.EXTRACTED)))
        assert session.scalar(waiting) == 0
        decisions = select(func.count()).where(AuditLog.action.in_(
            (AuditAction.AUTO_ACCEPT, AuditAction.ROUTE_REVIEW, AuditAction.ROUTE_REJECT))).group_by(
            AuditLog.document_id)
        assert set(session.scalars(decisions)) == {1}
