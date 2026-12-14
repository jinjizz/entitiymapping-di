"""The resolver engine: a standalone worker that claims queued jobs and runs the pipeline.

Runs as its own service (`python -m app.engine`). Several workers can run side by side: on Postgres
jobs are claimed with SELECT ... FOR UPDATE SKIP LOCKED, so each job runs exactly once."""

import logging
import os
import signal
import socket
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select

from propdocs_core.config import SETTINGS
from propdocs_core.constants import JobKind, JobStatus
from propdocs_core.db import ENGINE, init_db, session_scope
from propdocs_core.jobs import enqueue_job
from propdocs_core.models import EngineHeartbeat, Job
from propdocs_engine.jobs import run_job

LOG = logging.getLogger("engine")
LIVENESS_FILE = Path(tempfile.gettempdir()) / "propdocs-engine.alive"
ACTIVE_STATUSES = (JobStatus.QUEUED, JobStatus.RUNNING)


class EngineWorker:
    def __init__(self) -> None:
        self.worker_id = f"{socket.gethostname()}-{os.getpid()}-{uuid.uuid4().hex[:6]}"
        self.running = True
        self.last_scheduled = time.monotonic()
        self.completed = 0

    def stop(self, *_args: object) -> None:
        LOG.info("shutdown requested, finishing current job")
        self.running = False

    def heartbeat(self, job_id: int | None) -> None:
        """Record liveness in the database (for the console) and on disk (for the container health check)."""
        LIVENESS_FILE.write_text(str(time.time()))
        with session_scope() as session:
            row = session.get(EngineHeartbeat, self.worker_id)
            if row is None:
                row = EngineHeartbeat(worker_id=self.worker_id, hostname=socket.gethostname())
                session.add(row)
            row.last_seen_at = datetime.now(UTC)
            row.current_job_id = job_id
            row.jobs_completed = self.completed

    def claim(self) -> tuple[int, JobKind] | None:
        """Atomically take the oldest QUEUED job. Returns (job_id, kind), or None when the queue is empty."""
        with session_scope() as session:
            stmt = select(Job).where(Job.status == JobStatus.QUEUED).order_by(Job.id).limit(1)
            if ENGINE.dialect.name == "postgresql":
                stmt = stmt.with_for_update(skip_locked=True)
            job = session.scalar(stmt)
            if job is None:
                return None
            job.status = JobStatus.RUNNING
            return job.id, JobKind(job.kind)

    def schedule_sync(self) -> None:
        """Periodic re-sync of every source, so new or changed files flow in without anyone clicking."""
        interval = SETTINGS.SYNC_INTERVAL_SECONDS
        if SETTINGS.SCHEDULER == "airflow":
            return  # Airflow owns the schedule; the engine only executes
        if interval <= 0 or time.monotonic() - self.last_scheduled < interval:
            return
        self.last_scheduled = time.monotonic()
        with session_scope() as session:
            busy = session.scalar(select(Job.id).where(Job.status.in_(ACTIVE_STATUSES)).limit(1))
        if busy is None:
            LOG.info("scheduled sync: queued job %s", enqueue_job(JobKind.PIPELINE))

    def run_forever(self) -> None:
        """Poll, claim and run jobs until SIGTERM/SIGINT; the current job always finishes first."""
        signal.signal(signal.SIGTERM, self.stop)
        signal.signal(signal.SIGINT, self.stop)
        init_db()
        LOG.info("engine %s started (poll %.1fs, sync every %ss)", self.worker_id,
                 SETTINGS.ENGINE_POLL_SECONDS, SETTINGS.SYNC_INTERVAL_SECONDS or "never")
        while self.running:
            self.heartbeat(None)
            self.schedule_sync()
            claimed = self.claim()
            if claimed is None:
                time.sleep(SETTINGS.ENGINE_POLL_SECONDS)
                continue
            job_id, kind = claimed
            LOG.info("running job %s (%s)", job_id, kind)
            self.heartbeat(job_id)
            run_job(job_id, kind)
            self.completed += 1
        self.heartbeat(None)
