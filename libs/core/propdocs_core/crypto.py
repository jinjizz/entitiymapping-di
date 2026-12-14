"""Encryption for stored credentials and signing for sessions, both keyed by ``SETTINGS.SECRET_KEY``.

Client secrets, service-account keys and connector tokens are stored encrypted (Fernet: AES-128-CBC +
HMAC-SHA256) and never returned by the API; the console only ever sees a masked hint. Rotating SECRET_KEY
makes stored secrets unreadable, so they must be re-entered: that is deliberate, not a bug.
"""

import base64
import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken

from propdocs_core.config import SETTINGS

DEV_SECRET_PREFIX = "dev-only-"


class SecretUnreadableError(ValueError):
    """A stored secret was encrypted with a different SECRET_KEY."""


def _fernet() -> Fernet:
    digest = hashlib.sha256(f"propdocs-secrets:{SETTINGS.SECRET_KEY}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode() if plain else ""


def decrypt_secret(token: str) -> str:
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise SecretUnreadableError("stored secret was encrypted with another SECRET_KEY; enter it again") from exc


def signing_key(purpose: str) -> bytes:
    """A key derived for one purpose (sessions, sign-in state), so no two uses share key material."""
    return hmac.new(SETTINGS.SECRET_KEY.encode(), purpose.encode(), hashlib.sha256).digest()


def hash_token(token: str) -> str:
    """API tokens are stored as a keyed hash; the plain value is shown once, at creation."""
    return hmac.new(signing_key("api-tokens"), token.encode(), hashlib.sha256).hexdigest()


def mask(value: str, keep: int = 4) -> str:
    if not value:
        return ""
    return "•" * 8 + value[-keep:] if len(value) > keep * 2 else "•" * 8


def using_dev_secret() -> bool:
    return SETTINGS.SECRET_KEY.startswith(DEV_SECRET_PREFIX)
