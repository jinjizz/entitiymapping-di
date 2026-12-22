"""Container bootstrap: wait for the database, seed the demo once, build the search index.

Idempotent: an already seeded database is left alone (set PDR_FORCE_RESEED=1 to rebuild the demo).
With PDR_DEMO_DATA=false nothing synthetic is created: PDR_MASTER_LIST_PATH is loaded instead, on every start, so
an updated file is picked up by running the container again.

Usage: python -m propdocs_engine.cli.bootstrap"""

import logging
import os
import time

from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError

from propdocs_core.config import SETTINGS
from propdocs_core.db import ENGINE, init_db, session_scope
from propdocs_core.logs import configure_logging
from propdocs_core.models import Property
from propdocs_core.preflight import require_safe_configuration
from propdocs_core.search import request_reindex
from propdocs_engine.cli import import_properties, run_pipeline, seed_all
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


def load_own_data() -> None:
    """Start from the organisation's own master list. Documents arrive through the connections they add."""
    if SETTINGS.MASTER_LIST_PATH is None:
        LOG.info("demo data is off and no master list is set; import one with propdocs_engine.cli.import_properties")
    elif import_properties.main([str(SETTINGS.MASTER_LIST_PATH)]) != 0:
        raise SystemExit(f"the master list {SETTINGS.MASTER_LIST_PATH} could not be loaded; see the messages above")


def main() -> None:
    configure_logging("bootstrap")
    require_safe_configuration()
    wait_for_database()
    init_db()
    if not SETTINGS.DEMO_DATA:
        load_own_data()
        return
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
