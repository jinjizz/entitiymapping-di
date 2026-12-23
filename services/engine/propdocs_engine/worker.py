"""The resolver engine: a standalone worker that claims queued jobs and runs the pipeline.

Runs as its own service (`python -m propdocs_engine`). Run as many as you like: each job has one owner, a large
job is cut into parts that every idle worker helps with, and work held by a worker that dies is taken over when
its lease runs out (see ``queue`` and ``parts``)."""

import logging
import os
import signal
import socket
import tempfile
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select

from propdocs_core import runtime
from propdocs_core.config import SETTINGS
from propdocs_core.constants import JobKind, JobStatus, RunTrigger
from propdocs_core.db import init_db, session_scope
from propdocs_core.jobs import enqueue_job
from propdocs_core.models import EngineHeartbeat, Job
from propdocs_core.preflight import require_safe_configuration
from propdocs_engine import queue
from propdocs_engine.jobs import run_job
from propdocs_engine.parts import run_part
from propdocs_engine.pdf.ocr import installed_languages

LOG = logging.getLogger("engine")
LIVENESS_FILE = Path(tempfile.gettempdir()) / "propdocs-engine.alive"
ACTIVE_STATUSES = (JobStatus.QUEUED, JobStatus.RUNNING)


class EngineWorker:
    def __init__(self) -> None:
        self.worker_id = f"{socket.gethostname()}-{os.getpid()}-{uuid.uuid4().hex[:6]}"
        self.running = True
        self.last_scheduled = time.monotonic()
        self.completed = 0
        self.current_job: int | None = None
        self._stopped = threading.Event()

    def stop(self, *_args: object) -> None:
        LOG.info("shutdown requested, finishing current job")
        self.running = False

    def refresh_settings(self) -> None:
        """Take over what was changed in the console. Only between jobs, so a run keeps the settings it began with."""
        with session_scope() as session:
            runtime.apply(session)

    def heartbeat(self) -> None:
        """Record liveness in the database (for the console) and on disk (for the container health check)."""
        LIVENESS_FILE.write_text(str(time.time()))
        with session_scope() as session:
            row = session.get(EngineHeartbeat, self.worker_id)
            if row is None:
                row = EngineHeartbeat(worker_id=self.worker_id, hostname=socket.gethostname())
                session.add(row)
            row.last_seen_at = datetime.now(UTC)
            row.current_job_id = self.current_job
            row.jobs_completed = self.completed
            row.ocr_languages = "+".join(installed_languages()) or None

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
            LOG.info("scheduled sync: queued job %s", enqueue_job(JobKind.PIPELINE, RunTrigger.SCHEDULE))

    def work(self) -> bool:
        """Do one piece of work: a part of a job already running first, so runs finish, else a new job."""
        part = queue.claim_part(self.worker_id)
        if part is not None:
            run_part(part)
            return True
        claimed = queue.claim_job(self.worker_id)
        if claimed is None:
            return False
        claim, kind = claimed
        LOG.info("running job %s (%s), attempt %s", claim.id, kind, claim.attempt)
        self.current_job = claim.id
        with queue.keep_alive(Job, claim):
            run_job(claim.id, kind, self.worker_id)
        self.current_job = None
        self.completed += 1
        return True

    def _beat(self) -> None:
        """Say "alive" on a timer, so a long job does not make a healthy worker look dead."""
        while not self._stopped.wait(SETTINGS.ENGINE_HEARTBEAT_STALE_SECONDS / 3):
            try:
                self.heartbeat()
            except Exception:  # noqa: BLE001  (the database may be restarting; the next beat tries again)
                LOG.warning("heartbeat failed", exc_info=True)

    def run_forever(self) -> None:
        """Poll, claim and run jobs until SIGTERM/SIGINT; the current job always finishes first."""
        require_safe_configuration()
        signal.signal(signal.SIGTERM, self.stop)
        signal.signal(signal.SIGINT, self.stop)
        init_db()
        LOG.info("engine %s started (poll %.1fs, sync every %ss)", self.worker_id,
                 SETTINGS.ENGINE_POLL_SECONDS, SETTINGS.SYNC_INTERVAL_SECONDS or "never")
        self.heartbeat()
        beat = threading.Thread(target=self._beat, name="heartbeat", daemon=True)
        beat.start()
        while self.running:
            self.refresh_settings()
            self.schedule_sync()
            if not self.work():
                time.sleep(SETTINGS.ENGINE_POLL_SECONDS)
        self._stopped.set()
        beat.join()
        self.heartbeat()
