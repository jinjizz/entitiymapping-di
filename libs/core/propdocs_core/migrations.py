"""Ordered schema upgrades for databases that already hold data.

``create_all`` builds missing tables and ``add_missing_columns`` adds nullable columns. Anything else (a wider
column, a relaxed constraint) is one numbered step here. Each step runs once, inside the start-up transaction, and
is recorded in SCHEMA_MIGRATIONS. A new database is created at the latest shape, so it records the steps as done.

Rules for a new step: append it, never edit or reorder old ones, make it safe to run while the previous version of
the application is still serving (widen before you write, stop reading before you drop).
"""

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import Connection, text

LOG = logging.getLogger(__name__)
# Every service calls init_db at start-up; this key makes them take turns.
ADVISORY_LOCK_KEY = 7_233_045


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


MIGRATIONS: tuple[tuple[int, str, Callable[[Connection], None]], ...] = (
    (1, "widen master list columns", _widen_master_list),
    (2, "allow several properties per document", _allow_several_properties_per_document),
    (3, "group jobs into runs", _group_jobs_into_runs),
    (4, "move the schedule to the configuration", _move_schedule_to_environment),
)


def take_turn(conn: Connection) -> None:
    """Wait for any other service that is upgrading the schema right now."""
    if conn.dialect.name == "postgresql":
        conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": ADVISORY_LOCK_KEY})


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
