"""Change ``PDR_SECRET_KEY`` without losing what it locks: ``python -m propdocs_api.cli.rotate_secrets``.

1. Put the old key in ``PDR_SECRET_KEY_PREVIOUS`` and a new one in ``PDR_SECRET_KEY``; restart the services. Both are
   accepted now, and everything new uses the new one.
2. Run this. It locks every stored secret with the new key, in one transaction.
3. Empty ``PDR_SECRET_KEY_PREVIOUS`` and restart. People sign in again; access tokens that were not used since step 1
   stop working, and the console says when each was last used.

``--check`` changes nothing and says what still needs the old key."""

import argparse
import sys
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_core import environment
from propdocs_core.config import SETTINGS
from propdocs_core.crypto import SecretUnreadableError, decrypt_secret, encrypt_secret
from propdocs_core.db import session_scope
from propdocs_core.models import AppSetting, Connection, IdentityProvider, User


def _secrets(session: Session) -> Iterator[tuple[str, object, str]]:
    """Every column that holds a secret: a name for people, the row and the attribute."""
    for row in session.scalars(select(IdentityProvider).with_for_update()):
        yield f"sign-in, {row.provider}", row, "secret_encrypted"
    for row in session.scalars(select(Connection).with_for_update()):
        yield f"source, {row.name}", row, "secret_encrypted"
    for row in session.scalars(select(User).where(User.totp_secret_encrypted.is_not(None)).with_for_update()):
        yield f"authenticator app of {row.email}", row, "totp_secret_encrypted"


def _readable_now(token: str) -> bool:
    """Whether the key in use opens it, without help from the old one."""
    previous, SETTINGS.SECRET_KEY_PREVIOUS = SETTINGS.SECRET_KEY_PREVIOUS, ""
    try:
        decrypt_secret(token)
        return True
    except SecretUnreadableError:
        return False
    finally:
        SETTINGS.SECRET_KEY_PREVIOUS = previous


def rotate(session: Session, check: bool = False) -> tuple[list[str], list[str]]:
    """Returns what was (or with ``check`` would be) locked again, and what neither key opens."""
    moved, lost = [], []

    def again(name: str, token: str) -> str:
        if not token or _readable_now(token):
            return token
        try:
            plain = decrypt_secret(token)
        except SecretUnreadableError:
            lost.append(name)
            return token
        moved.append(name)
        return encrypt_secret(plain)

    for name, row, column in _secrets(session):
        token = getattr(row, column) or ""
        if (new := again(name, token)) != token and not check:
            setattr(row, column, new)
    row = session.get(AppSetting, environment.STORE_KEY, with_for_update=True)
    if row is not None:
        values = {k: again(f"configuration, {k}", v) if k in environment.VARIABLES
                  and environment.VARIABLES[k].kind == "secret" else v for k, v in row.value.items()}
        if values != row.value and not check:
            row.value = values
    return moved, lost


def main() -> int:
    """Rotate and report. 1 when something could not be read with either key."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only say what still needs the old key")
    check = parser.parse_args().check
    with session_scope() as session:
        moved, lost = rotate(session, check)
    for name in moved:
        print(("needs the old key: " if check else "locked with the new key: ") + name)
    for name in lost:
        print(f"NOT readable with either key, enter it again in the console: {name}")
    if not moved and not lost:
        print("Everything stored is locked with the key in use. PDR_SECRET_KEY_PREVIOUS can be removed.")
    return 1 if lost else 0


if __name__ == "__main__":
    sys.exit(main())
