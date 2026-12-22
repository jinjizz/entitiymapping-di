"""Database engine, session helpers and schema bootstrap."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from propdocs_core.config import SETTINGS


class Base(DeclarativeBase):
    pass


def _make_engine(url: str) -> Engine:
    is_sqlite = url.startswith("sqlite")
    if is_sqlite:
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, connect_args={"check_same_thread": False} if is_sqlite else {})
    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _set_pragmas(dbapi_conn, _record) -> None:  # noqa: ANN001
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


ENGINE = _make_engine(SETTINGS.DATABASE_URL)
SESSION_FACTORY = sessionmaker(bind=ENGINE, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    with SESSION_FACTORY() as session:
        yield session


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional scope for scripts and background jobs."""
    with SESSION_FACTORY() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


def init_db(drop: bool = False) -> None:
    """Create or upgrade the schema. Safe to call from every service at the same time: they take turns."""
    import propdocs_core.models  # noqa: F401  (registers tables)
    from propdocs_core import migrations

    with ENGINE.begin() as conn:
        migrations.take_turn(conn)
        if drop:
            Base.metadata.drop_all(conn)
        fresh = not inspect(conn).has_table("DOCUMENTS")
        Base.metadata.create_all(conn)
        migrations.run(conn, fresh)
    add_missing_columns()
    retire_old_roles()


def retire_old_roles() -> int:
    """Move users off roles that no longer exist (``RETIRED_ROLES``). Idempotent; returns rows changed."""
    from propdocs_core.constants import RETIRED_ROLES, Role

    changed = 0
    with ENGINE.begin() as conn:
        for old, new in RETIRED_ROLES.items():
            # A deactivated user still needs a valid role, so re-enabling them later is one deliberate click.
            params = {"new": str(new or Role.DOCUMENT_MANAGER), "old": old, "active": new is not None}
            sql = 'UPDATE "USERS" SET role = :new' + ("" if new else ", active = :active") + " WHERE role = :old"
            changed += conn.execute(text(sql), params).rowcount or 0
    return changed


def add_missing_columns() -> list[str]:
    """Additive schema upgrade: add nullable columns that the models define but an older database lacks.

    ``create_all`` creates missing tables but never alters existing ones. New columns in this codebase are
    always nullable, so adding them is safe online and needs no data migration. Anything beyond that
    (a wider column, a relaxed constraint) is a numbered step in ``migrations``. Returns what was added."""
    inspector = inspect(ENGINE)
    added = []
    with ENGINE.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not inspector.has_table(table.name):
                continue
            present = {c["name"] for c in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in present or not column.nullable:
                    continue
                ddl = column.type.compile(dialect=ENGINE.dialect)
                conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {ddl}'))
                added.append(f"{table.name}.{column.name}")
    return added
