"""What Postgres itself refuses, whatever the application code does.

Three rules, the database's half of controls the services already have:

1. **Row-level security for the public website.** Public requests run as ``DB_PUBLIC_ROLE``. It sees listed properties,
   published assignments and documents of a public type somebody or a calibrated match accepted, and never a document's
   text. A forgotten filter in a query returns nothing instead of a lease.
2. **Append-only history.** AUDIT_LOG and PLATFORM_EVENTS refuse UPDATE, DELETE and TRUNCATE.
3. **Services need not own the tables.** ``DB_APP_ROLE`` may read and write rows, not change the schema, the policies
   or the history. Grant it to the login the services use and let only the deploy job connect as the owner.

Applied with the schema and only when it changed. Does nothing on SQLite. A login that may not create roles needs
``deploy/postgres/roles.sql`` run once by a database administrator; until then System health says so.
"""

import hashlib
import logging
import re

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

from propdocs_core.config import SETTINGS
from propdocs_core.constants import ACCEPTED_STATUSES, PUBLIC_DOC_TYPES

LOG = logging.getLogger(__name__)
APPEND_ONLY = ("AUDIT_LOG", "PLATFORM_EVENTS")
SCOPED = ("PROPERTIES", "DOCUMENTS", "ASSIGNMENTS")
# What the public role may read. Of a document: enough to list and serve it, not what it says.
PUBLIC_READS: dict[str, tuple[str, ...]] = {
    "PROPERTIES": (),
    "SITE_CONTENT": ("page_id", "published", "version"),
    "SOURCES": ("id", "name", "kind", "root"),
    "ASSIGNMENTS": ("id", "document_id", "property_id", "is_published", "superseded_by_document_id"),
    "DOCUMENTS": ("id", "source_id", "rel_path", "file_name", "sha256", "size_bytes", "page_count", "doc_type",
                  "status"),
    "ENQUIRIES": ("id",),  # to learn the id of the row it just wrote; the message itself cannot be read back
}
_ROLE_NAME = re.compile(r"[a-z_][a-z0-9_]{0,62}")
_state: dict[str, bool] = {}


def _in(values: frozenset) -> str:
    return ", ".join(f"'{v}'" for v in sorted(values))


def _role(name: str) -> str:
    if not _ROLE_NAME.fullmatch(name):
        raise ValueError(f"not a plain Postgres role name: {name!r}")
    return f'"{name}"'


def _policies(public: str, app: str) -> list[str]:
    visible = {
        "PROPERTIES": "is_listed",
        "DOCUMENTS": f"status IN ({_in(ACCEPTED_STATUSES)}) AND doc_type IN ({_in(PUBLIC_DOC_TYPES)})",
        # The sub-select runs under the policy on DOCUMENTS, so both must agree before a row is seen. Correlated, so
        # that one property's documents cost a few index look-ups and not a pass over the table.
        "ASSIGNMENTS": 'is_published AND superseded_by_document_id IS NULL '
                       'AND EXISTS (SELECT 1 FROM "DOCUMENTS" d WHERE d.id = document_id)',
    }
    out = []
    for table in SCOPED:
        out += [f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY',
                f'DROP POLICY IF EXISTS pdr_public ON "{table}"',
                f'CREATE POLICY pdr_public ON "{table}" FOR SELECT TO {public} USING ({visible[table]})',
                f'DROP POLICY IF EXISTS pdr_app ON "{table}"',
                f'CREATE POLICY pdr_app ON "{table}" TO {app} USING (true) WITH CHECK (true)']
    return out


def _append_only() -> list[str]:
    out = ["""CREATE OR REPLACE FUNCTION pdr_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
              BEGIN RAISE EXCEPTION USING MESSAGE = TG_TABLE_NAME || ' is append-only',
              ERRCODE = 'insufficient_privilege'; END $$"""]
    for table in APPEND_ONLY:
        out += [f'DROP TRIGGER IF EXISTS pdr_append_only ON "{table}"',
                f'CREATE TRIGGER pdr_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON "{table}" '
                "FOR EACH STATEMENT EXECUTE FUNCTION pdr_append_only()"]
    return out


def _grants(tables: list[str], public: str, app: str) -> list[str]:
    out = [f"GRANT USAGE ON SCHEMA public TO {public}, {app}",
           f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {app}",
           f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {public}"]
    for table in tables:
        rights = "SELECT, INSERT" if table in APPEND_ONLY else "SELECT, INSERT, UPDATE, DELETE"
        out.append(f'GRANT {rights} ON "{table}" TO {app}')
    for table, columns in PUBLIC_READS.items():
        only = f" ({', '.join(columns)})" if columns else ""
        out.append(f'GRANT SELECT{only} ON "{table}" TO {public}')
    return [*out, f'GRANT INSERT ON "ENQUIRIES" TO {public}', f'GRANT USAGE ON SEQUENCE "ENQUIRIES_id_seq" TO {public}']


def _create_roles(conn: Connection) -> bool:
    """Make the two roles and let this login act as them. False when it is not allowed to and they are missing."""
    for name in (SETTINGS.DB_PUBLIC_ROLE, SETTINGS.DB_APP_ROLE):
        role = _role(name)
        try:
            with conn.begin_nested():
                if not conn.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :n"), {"n": name}).scalar():
                    conn.exec_driver_sql(f"CREATE ROLE {role} NOLOGIN")
                if not conn.execute(text("SELECT pg_has_role(current_user, :n, 'MEMBER')"), {"n": name}).scalar():
                    conn.exec_driver_sql(f"GRANT {role} TO CURRENT_USER")
        except DBAPIError as exc:
            LOG.warning("role %s is not available (%s): have a database administrator run deploy/postgres/roles.sql",
                        name, str(exc.orig).strip().splitlines()[0])
            return False
    # The services' login acts as the public role too.
    try:
        with conn.begin_nested():
            conn.exec_driver_sql(f"GRANT {_role(SETTINGS.DB_PUBLIC_ROLE)} TO {_role(SETTINGS.DB_APP_ROLE)}")
    except DBAPIError:
        pass  # roles.sql grants it
    return True


def statements(tables: list[str]) -> list[str]:
    """Everything this module wants the database to enforce, in order."""
    public, app = _role(SETTINGS.DB_PUBLIC_ROLE), _role(SETTINGS.DB_APP_ROLE)
    return [*_append_only(), *_grants(tables, public, app), *_policies(public, app)]


def apply(engine: Engine) -> bool:
    """Bring roles, grants, policies and triggers up to date. Returns whether anything was done."""
    from propdocs_core import migrations
    from propdocs_core.db import Base

    if engine.dialect.name != "postgresql":
        return False
    wanted = statements([t.name for t in Base.metadata.sorted_tables])
    mark = "propdocs-security:" + hashlib.sha256("\n".join(wanted).encode()).hexdigest()[:16]
    with engine.begin() as conn:
        migrations.take_turn(conn)
        found = conn.execute(text("SELECT obj_description('\"PROPERTIES\"'::regclass)")).scalar()
        if found == mark or not _create_roles(conn):
            return False
        # Policies need a short exclusive lock. Rather fail this start than queue every reader behind a long one.
        conn.exec_driver_sql("SET LOCAL lock_timeout = '15s'")
        for statement in wanted:
            conn.exec_driver_sql(statement)
        conn.exec_driver_sql(f"COMMENT ON TABLE \"PROPERTIES\" IS '{mark}'")
    _state.clear()
    LOG.info("database roles, row-level security and append-only history are in place")
    return True


def public_role_ready() -> bool:
    """Whether public requests can run under row-level security. Asked once per process; looked up again until yes."""
    from propdocs_core.db import ENGINE

    if not _state.get("ready"):
        _state["ready"] = status(ENGINE)["active"]
    return _state["ready"]


def status(engine: Engine) -> dict:
    """For System health: is row-level security on, and may this login act as the public role."""
    if engine.dialect.name != "postgresql":
        return {"active": False, "detail": "SQLite has no row-level security: for development only"}
    with engine.connect() as conn:
        policies = conn.execute(text("SELECT count(*) FROM pg_policies WHERE policyname = 'pdr_public'")).scalar()
        member = conn.execute(text("SELECT count(*) FROM pg_roles WHERE rolname = :n "
                                   "AND pg_has_role(current_user, oid, 'MEMBER')"),
                              {"n": SETTINGS.DB_PUBLIC_ROLE}).scalar()
    if policies == len(SCOPED) and member:
        return {"active": True, "detail": "the database itself hides unpublished documents from the website"}
    return {"active": False, "detail": "row-level security is off: run deploy/postgres/roles.sql as a database "
                                       "administrator, then restart the backend"}
