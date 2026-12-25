"""Ordered schema upgrades for databases that already hold data.

``create_all`` builds missing tables and ``add_missing_columns`` adds nullable columns. Anything else (a wider
column, a relaxed constraint) is one numbered step here. Each step runs once, inside the start-up transaction, and
is recorded in SCHEMA_MIGRATIONS. A new database is created at the latest shape, so it records the steps as done.

Rules for a new step: append it, never edit or reorder old ones, make it safe to run while the previous version of
the application is still serving (widen before you write, stop reading before you drop).
"""

import json
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

LOG = logging.getLogger(__name__)
# Every service calls init_db at start-up; this key makes them take turns.
ADVISORY_LOCK_KEY = 7_233_045
WAIT_SECONDS = 180.0


def _widen_master_list(conn: Connection) -> None:
    """Codes, postcodes and street names from any country, not only the demo's."""
    if conn.dialect.name != "postgresql":
        return  # SQLite does not enforce lengths
    for column, size in (("pin", 48), ("property_code", 40), ("street_number", 16), ("street_name", 160),
                         ("city", 80), ("zipcode", 16)):
        conn.execute(text(f'ALTER TABLE "PROPERTIES" ALTER COLUMN "{column}" TYPE VARCHAR({size})'))


def _allow_several_properties_per_document(conn: Connection) -> None:
    """A lease can cover five buildings: unique per (document, property), no longer per document."""
    if conn.dialect.name != "postgresql":
        return  # a SQLite development database is rebuilt by seeding again
    conn.execute(text('ALTER TABLE "ASSIGNMENTS" DROP CONSTRAINT IF EXISTS "ASSIGNMENTS_document_id_key"'))
    conn.execute(text('CREATE UNIQUE INDEX IF NOT EXISTS "uq_assignment_document_property" '
                      'ON "ASSIGNMENTS" (document_id, property_id)'))
    conn.execute(text('CREATE INDEX IF NOT EXISTS "ix_ASSIGNMENTS_document_id" ON "ASSIGNMENTS" (document_id)'))


def _group_jobs_into_runs(conn: Connection) -> None:
    """Older jobs become runs of their own, so the history is still there after the upgrade."""
    if conn.dialect.name != "postgresql":
        return  # a SQLite development database is rebuilt by seeding again
    conn.execute(text('ALTER TABLE "JOBS" ADD COLUMN IF NOT EXISTS "run_id" INTEGER REFERENCES "RUNS" (id)'))
    conn.execute(text('CREATE INDEX IF NOT EXISTS "ix_JOBS_run_id" ON "JOBS" (run_id)'))
    conn.execute(text('''
        INSERT INTO "RUNS" (pipeline, key, trigger, created_at)
        SELECT CASE kind WHEN 'TRAIN' THEN 'learning' ELSE 'documents' END, 'job/' || id, 'PERSON', created_at
        FROM "JOBS" WHERE run_id IS NULL AND kind IN ('PIPELINE', 'INGEST', 'RESOLVE', 'TRAIN')
        ORDER BY id'''))
    conn.execute(text('''UPDATE "JOBS" SET run_id = "RUNS".id FROM "RUNS" WHERE "RUNS".key = 'job/' || "JOBS".id'''))


def _move_schedule_to_environment(conn: Connection) -> None:
    """How often sources are checked moved from the tuning settings to the installation's configuration."""
    select = text('SELECT value FROM "APP_SETTINGS" WHERE key = :key')
    row = conn.execute(select, {"key": "RUNTIME_SETTINGS"}).scalar()
    values = json.loads(row) if isinstance(row, str) else dict(row or {})
    if "SYNC_INTERVAL_SECONDS" not in values or conn.execute(select, {"key": "ENVIRONMENT"}).scalar():
        return
    moved = {"SYNC_INTERVAL_SECONDS": str(values.pop("SYNC_INTERVAL_SECONDS"))}
    cast = "CAST(:value AS JSON)" if conn.dialect.name == "postgresql" else ":value"
    conn.execute(text(f'UPDATE "APP_SETTINGS" SET value = {cast} WHERE key = \'RUNTIME_SETTINGS\''),
                 {"value": json.dumps(values)})
    conn.execute(text(f'INSERT INTO "APP_SETTINGS" (key, value, updated_at) VALUES (\'ENVIRONMENT\', {cast}, :now)'),
                 {"value": json.dumps(moved), "now": datetime.now(UTC)})


def _room_for_whole_addresses(conn: Connection) -> None:
    """Who did something is an email address, up to 200 characters. The columns held 80 or 120, so a decision by a
    person with a long address failed. The rest of this version is new tables and nullable columns, which are added by
    themselves; this number is also what services that do not manage the schema wait for."""
    if conn.dialect.name != "postgresql":
        return  # SQLite does not enforce lengths
    for table, column in (("AUDIT_LOG", "actor"), ("PLATFORM_EVENTS", "actor"), ("SITE_REVISIONS", "actor"),
                          ("SPOT_CHECKS", "checked_by"), ("MATCH_MODELS", "trained_by"), ("JOBS", "started_by"),
                          ("IDENTITY_PROVIDERS", "updated_by"), ("APP_SETTINGS", "updated_by"),
                          ("CONNECTIONS", "created_by"), ("SITE_CONTENT", "updated_by"), ("API_TOKENS", "created_by"),
                          ("ENQUIRIES", "handled_by")):
        conn.execute(text(f'ALTER TABLE "{table}" ALTER COLUMN "{column}" TYPE VARCHAR(200)'))


def _index_what_is_public(conn: Connection) -> None:
    conn.execute(text('CREATE INDEX IF NOT EXISTS "ix_DOCUMENTS_public" ON "DOCUMENTS" (status, doc_type, id)'))


MIGRATIONS: tuple[tuple[int, str, Callable[[Connection], None]], ...] = (
    (1, "widen master list columns", _widen_master_list),
    (2, "allow several properties per document", _allow_several_properties_per_document),
    (3, "group jobs into runs", _group_jobs_into_runs),
    (4, "move the schedule to the configuration", _move_schedule_to_environment),
    (5, "sessions, second factor, provisioning, idempotency", _room_for_whole_addresses),
    (6, "index what is public", _index_what_is_public),
)


def take_turn(conn: Connection) -> None:
    """Wait for any other service that is upgrading the schema right now."""
    if conn.dialect.name == "postgresql":
        conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": ADVISORY_LOCK_KEY})


def wait_until_current(engine: Engine, seconds: float = WAIT_SECONDS) -> None:
    """Block until the deploy job has brought the schema to this version of the code. Raises when it does not."""
    newest, deadline = MIGRATIONS[-1][0], time.monotonic() + seconds
    while True:
        try:
            with engine.connect() as conn:
                found = conn.execute(text('SELECT max(version) FROM "SCHEMA_MIGRATIONS"')).scalar() or 0
        except DBAPIError:  # the database is starting, or the first deploy has not created the table yet
            found = 0
        if found >= newest:
            return
        if time.monotonic() > deadline:
            raise RuntimeError(f"the database schema is at step {found}, this version needs {newest}: run the "
                               "schema job (python -m propdocs_engine.cli.migrate) with the owner's login")
        LOG.info("waiting for the schema: at step %s, need %s", found, newest)
        time.sleep(2)


def run(conn: Connection, fresh: bool) -> list[str]:
    """Apply the steps this database has not seen. On a ``fresh`` one, only record them. Returns names applied."""
    done = set(conn.execute(text('SELECT version FROM "SCHEMA_MIGRATIONS"')).scalars())
    applied = []
    for version, name, step in MIGRATIONS:
        if version in done:
            continue
        if not fresh:
            LOG.info("schema migration %s: %s", version, name)
            step(conn)
            applied.append(name)
        conn.execute(text('INSERT INTO "SCHEMA_MIGRATIONS" (version, name, applied_at) VALUES (:v, :n, :t)'),
                     {"v": version, "n": name, "t": datetime.now(UTC)})
    return applied
