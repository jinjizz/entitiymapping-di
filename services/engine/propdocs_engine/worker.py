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

from sqlalchemy.exc import OperationalError

from propdocs_core import runtime
from propdocs_core.config import SETTINGS
from propdocs_core.db import init_db, session_scope
from propdocs_core.models import EngineHeartbeat, Job
from propdocs_core.preflight import require_safe_configuration
from propdocs_engine import queue, schedule, status_server
from propdocs_engine.jobs import run_job
from propdocs_engine.parts import run_part
from propdocs_engine.pdf.ocr import installed_languages

LOG = logging.getLogger("engine")
LIVENESS_FILE = Path(tempfile.gettempdir()) / "propdocs-engine.alive"
LOOK_AT_SCHEDULE_SECONDS = 10.0
TIDY_UP_SECONDS = 3600.0


def alive() -> bool:
    """Whether the heartbeat still beats. It has its own thread, so a long job is no excuse; allow a few missed."""
    try:
        age = time.time() - float(LIVENESS_FILE.read_text())
    except (OSError, ValueError):
        return False
    return age < SETTINGS.ENGINE_HEARTBEAT_STALE_SECONDS * 4


class EngineWorker:
    def __init__(self) -> None:
        self.worker_id = f"{socket.gethostname()}-{os.getpid()}-{uuid.uuid4().hex[:6]}"
        self.running = True
        self.started = datetime.now(UTC)
        self.next_look = 0.0
        self.next_tidy = time.monotonic() + 60
        self.completed = 0
        self.current_job: int | None = None
        self._stopped = threading.Event()

    def stop(self, *_args: object) -> None:
        """Finish the documents in hand, hand the rest of the job to another worker, and leave."""
        LOG.info("shutdown requested, finishing the part in hand")
        self.running = False
        queue.STOPPING.set()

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

    def keep_time(self) -> None:
        """Start runs that are due and, once an hour, clear out old operational records."""
        now = time.monotonic()
        if now >= self.next_look:
            self.next_look = now + LOOK_AT_SCHEDULE_SECONDS
            schedule.start_what_is_due(self.started)
        if now >= self.next_tidy:
            self.next_tidy = now + TIDY_UP_SECONDS
            schedule.tidy_up()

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
        try:
            with queue.keep_alive(Job, claim):
                run_job(claim.id, kind, self.worker_id)
        except queue.HandedBackError:
            queue.hand_back(claim)
            LOG.info("job %s handed back for another worker", claim.id)
            return True
        finally:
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
        """Poll, claim and run jobs until SIGTERM/SIGINT; the documents in hand are always finished first."""
        require_safe_configuration()
        signal.signal(signal.SIGTERM, self.stop)
        signal.signal(signal.SIGINT, self.stop)
        init_db()
        LOG.info("engine %s started (poll %.1fs, sync every %ss)", self.worker_id,
                 SETTINGS.ENGINE_POLL_SECONDS, SETTINGS.SYNC_INTERVAL_SECONDS or "never")
        self.heartbeat()
        beat = threading.Thread(target=self._beat, name="heartbeat", daemon=True)
        beat.start()
        if SETTINGS.METRICS_PORT:
            status_server.serve(SETTINGS.METRICS_PORT, alive)
        while self.running:
            try:
                self.refresh_settings()
                self.keep_time()
                busy = self.work()
            except OperationalError:  # the database is failing over; crash-looping would only add load
                LOG.warning("the database does not answer; trying again", exc_info=True)
                busy = False
            if not busy:
                queue.STOPPING.wait(SETTINGS.ENGINE_POLL_SECONDS)
        self._stopped.set()
        beat.join()
        self.heartbeat()
