"""Bring the database schema up to this version, then stop: ``python -m propdocs_engine.cli.migrate``.

For installations where services do not own the tables (``PDR_MANAGE_SCHEMA=false``). Run it once per release with the
owner's login, before or while the new services start: they wait until it has finished. It also creates the database
roles, row-level security and the append-only history (``propdocs_core.security``). Safe to repeat."""

import logging
import sys

from propdocs_core import security
from propdocs_core.config import SETTINGS
from propdocs_core.db import ENGINE, init_db
from propdocs_core.logs import configure_logging

LOG = logging.getLogger("migrate")


def main() -> int:
    """Upgrade, then say whether row-level security is on. 0 when the schema is current."""
    configure_logging("migrate")
    SETTINGS.MANAGE_SCHEMA = True  # this is the job that does
    init_db()
    state = security.status(ENGINE)
    LOG.info("schema is current; row-level security %s: %s", "on" if state["active"] else "OFF", state["detail"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
