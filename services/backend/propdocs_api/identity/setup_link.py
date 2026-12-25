"""The first sign-in on a new installation, before the company directory is connected.

A production console is closed to everyone, including the person setting it up. This makes one signed link that
works once, within half an hour, and only while it is the latest one made."""

import secrets

from sqlalchemy import update
from sqlalchemy.orm import Session

from propdocs_api.identity import session as sessions
from propdocs_core.config import SETTINGS
from propdocs_core.constants import SETUP_PROVIDER
from propdocs_core.models import AppSetting

PROVIDER, EMAIL = SETUP_PROVIDER, "setup@localhost"
TTL_MINUTES = 30
_KEY, _PURPOSE = "SETUP_LINK", "setup"


def create(session: Session) -> str:
    """A new link; any earlier one stops working."""
    code = secrets.token_urlsafe(24)
    row = session.get(AppSetting, _KEY)
    if row is None:
        session.add(AppSetting(key=_KEY, value={"code": code}, updated_by=EMAIL))
    else:
        row.value = {"code": code}
    session.commit()
    token = sessions.signed({"code": code}, _PURPOSE, TTL_MINUTES)
    return f"{SETTINGS.ADMIN_PUBLIC_URL.rstrip('/')}/api/auth/setup/{token}"


def redeem(session: Session, token: str) -> bool:
    """True once for the latest unexpired link. Two people opening it at the same moment cannot both win."""
    claims = sessions.verified(token, _PURPOSE)
    row = session.get(AppSetting, _KEY, with_for_update=True)
    if not claims or row is None or not row.value.get("code"):
        return False
    if not secrets.compare_digest(str(row.value["code"]), str(claims.get("code"))):
        return False
    session.execute(update(AppSetting).where(AppSetting.key == _KEY).values(value={"code": None}))
    return True
