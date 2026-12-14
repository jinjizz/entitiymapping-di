"""The sources this server can read right now: built-in mounted folders plus enabled console connections.

Resolved on every call, so a newly mounted share or a connection switched on in the console appears without a
restart. This is the only module that decrypts repository credentials; the backend and the engine never do.
"""

import logging

from sqlalchemy import select

from propdocs_connectors.config import CONNECTOR_SETTINGS
from propdocs_connectors.errors import SourceError, ToolError
from propdocs_connectors.providers import SourceProvider, build_provider, discover_folders
from propdocs_core.crypto import SecretUnreadableError, decrypt_secret
from propdocs_core.db import SESSION_FACTORY
from propdocs_core.models import Connection

LOG = logging.getLogger("connectors.sources")


def all_sources() -> dict[str, SourceProvider]:
    return {**discover_folders(CONNECTOR_SETTINGS.CONNECTOR_ROOT), **enabled_connections()}


def get_source(name: str) -> SourceProvider:
    provider = all_sources().get(name)
    if provider is None:
        raise ToolError(f"unknown source {name!r}")
    return provider


def enabled_connections() -> dict[str, SourceProvider]:
    """One provider per enabled connection. A connection that cannot be built is skipped and logged, not fatal."""
    try:
        with SESSION_FACTORY() as session:
            rows = session.scalars(select(Connection).where(Connection.enabled.is_(True))).all()
    except Exception:  # noqa: BLE001  (no database: the mounted folders still work)
        return {}
    providers: dict[str, SourceProvider] = {}
    for row in rows:
        try:
            providers[row.name] = build_provider(row.kind, row.config, decrypt_secret(row.secret_encrypted))
        except (SourceError, SecretUnreadableError, KeyError) as exc:
            LOG.warning("connection %r skipped: %s", row.name, exc)
    return providers


def stored_connection(name: str) -> Connection | None:
    with SESSION_FACTORY() as session:
        return session.scalar(select(Connection).where(Connection.name == name))
