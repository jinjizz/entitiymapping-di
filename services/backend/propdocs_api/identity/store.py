"""Stored identity configuration, platform switches and the platform event log."""

import logging

from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.constants import PlatformAction
from propdocs_core.crypto import decrypt_secret
from propdocs_core.models import AppSetting, IdentityProvider, PlatformEvent

LOG = logging.getLogger("security")
REQUIRE_SIGN_IN = "REQUIRE_SIGN_IN"


def provider_row(session: Session, provider_id: str) -> IdentityProvider:
    row = session.get(IdentityProvider, provider_id)
    if row is None:
        row = IdentityProvider(provider=provider_id, enabled=False, config={}, secret_encrypted="")
        session.add(row)
        session.flush()
    return row


def provider_secret(row: IdentityProvider) -> str:
    return decrypt_secret(row.secret_encrypted)


def get_flag(session: Session, key: str, default: bool = False) -> bool:
    row = session.get(AppSetting, key)
    return bool(row.value.get("enabled", default)) if row else default


def set_flag(session: Session, key: str, enabled: bool, actor: str) -> None:
    row = session.get(AppSetting, key)
    if row is None:
        session.add(AppSetting(key=key, value={"enabled": enabled}, updated_by=actor))
    else:
        row.value, row.updated_by = {"enabled": enabled}, actor


def record(session: Session, action: PlatformAction, actor: str, target: str | None = None,
           detail: str | None = None) -> None:
    """Write one line of history, and the same line to the log for a security team's own tools (SIEM)."""
    LOG.info("platform event", extra={"fields": {"event": str(action), "actor": actor, "target": target,
                                                 "detail": detail}})
    session.add(PlatformEvent(action=action, actor=actor[:120], target=target and target[:120],
                              detail=(detail or "")[:400] or None))


def sign_in_required(session: Session) -> bool:
    """True when the console needs a session. Demo sign-in implies it: the point is to sign in as a role.
    Production always needs one, whatever the switch says: an unconfigured console must be closed, not open."""
    return SETTINGS.ENVIRONMENT == "production" or SETTINGS.DEMO_LOGIN or get_flag(session, REQUIRE_SIGN_IN)
