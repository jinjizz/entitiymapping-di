"""Container bootstrap: wait for the database, seed the demo once, build the search index.

Idempotent: an already seeded database is left alone (set PDR_FORCE_RESEED=1 to rebuild).
Usage: python -m propdocs_engine.cli.bootstrap"""

import logging
import os
import time

from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError

from propdocs_core.db import ENGINE, init_db, session_scope
from propdocs_core.logs import configure_logging
from propdocs_core.models import Property
from propdocs_core.search import request_reindex
from propdocs_engine.cli import run_pipeline, seed_all
from propdocs_engine.pipeline.ingest import archive_backfill

LOG = logging.getLogger("bootstrap")
DB_WAIT_SECONDS = 60


def wait_for_database() -> None:
    deadline = time.monotonic() + DB_WAIT_SECONDS
    while True:
        try:
            with ENGINE.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except OperationalError:
            if time.monotonic() > deadline:
                raise
            LOG.info("database not ready, retrying")
            time.sleep(2)


def main() -> None:
    configure_logging("bootstrap")
    wait_for_database()
    init_db()
    with session_scope() as session:
        seeded = (session.scalar(select(func.count()).select_from(Property)) or 0) > 0
    if seeded and os.environ.get("PDR_FORCE_RESEED") != "1":
        LOG.info("database already seeded; backfilling object storage and rebuilding the search index")
        with session_scope() as session:
            archive_backfill(session)
        request_reindex()
        return
    seed_all.main()
    run_pipeline.main()


if __name__ == "__main__":
    main()
