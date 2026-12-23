"""Do one whole run in this process, recorded like any other.  Usage: python -m propdocs_engine.cli.run_pipeline"""

import time
from datetime import UTC, datetime, timedelta

from propdocs_core.constants import JobKind, JobStatus, Pipeline, RunTrigger
from propdocs_core.db import session_scope
from propdocs_core.jobs import open_run
from propdocs_core.logs import configure_logging
from propdocs_core.models import Job
from propdocs_engine.jobs import run_job

# Long enough that no worker takes the job for abandoned while this process is on it.
OWN_LEASE = timedelta(hours=12)


def main() -> None:
    """Collect, match, check and catalogue once. Exits with an error when the run fails."""
    configure_logging("engine")
    started = time.perf_counter()
    with session_scope() as session:
        run = open_run(session, Pipeline.DOCUMENTS, RunTrigger.SCHEDULE)
        job = Job(kind=JobKind.PIPELINE, run_id=run.id, status=JobStatus.RUNNING, attempts=1,
                  lease_until=datetime.now(UTC) + OWN_LEASE)
        session.add(job)
        session.flush()
        job_id = job.id
    run_job(job_id, JobKind.PIPELINE, "command-line")
    with session_scope() as session:
        job = session.get(Job, job_id)
        print(f"{job.status}: {job.message} in {time.perf_counter() - started:.1f}s")
        if job.status == JobStatus.FAILED:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
