"""Encryption for stored credentials and signing for sessions, both keyed by ``SETTINGS.SECRET_KEY``.

Client secrets, service-account keys and connector tokens are stored encrypted (Fernet: AES-128-CBC +
HMAC-SHA256) and never returned by the API; the console only ever sees a masked hint.

To change SECRET_KEY, start the services with the new one and the old one in SECRET_KEY_PREVIOUS: both can be read,
only the new one writes. ``python -m propdocs_api.cli.rotate_secrets`` then locks everything stored with the new key.
Without the old key, stored secrets are unreadable and must be entered again.
"""

import base64
import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from propdocs_core.config import SETTINGS

DEV_SECRET_PREFIX = "dev-only-"


class SecretUnreadableError(ValueError):
    """A stored secret was encrypted with a different SECRET_KEY."""


def _keys() -> list[str]:
    """The key in use first, then the one being retired, if any."""
    return [key for key in (SETTINGS.SECRET_KEY, SETTINGS.SECRET_KEY_PREVIOUS) if key]


def _fernet() -> MultiFernet:
    digests = (hashlib.sha256(f"propdocs-secrets:{key}".encode()).digest() for key in _keys())
    return MultiFernet([Fernet(base64.urlsafe_b64encode(digest)) for digest in digests])


def encrypt_secret(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode() if plain else ""


def decrypt_secret(token: str) -> str:
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise SecretUnreadableError("stored secret was encrypted with another SECRET_KEY; enter it again") from exc


def rotate_secret(token: str) -> str:
    """The same secret, locked with the key in use now."""
    return encrypt_secret(decrypt_secret(token))


def signing_key(purpose: str, secret_key: str | None = None) -> bytes:
    """A key derived for one purpose (sessions, sign-in state), so no two uses share key material."""
    return hmac.new((secret_key or SETTINGS.SECRET_KEY).encode(), purpose.encode(), hashlib.sha256).digest()


def hash_token(token: str) -> str:
    """API tokens are stored as a keyed hash; the plain value is shown once, at creation."""
    return token_hashes(token)[0]


def token_hashes(token: str) -> list[str]:
    """The hash under the key in use, then under the one being retired: a token outlives a change of key."""
    return [hmac.new(signing_key("api-tokens", key), token.encode(), hashlib.sha256).hexdigest() for key in _keys()]


def mask(value: str, keep: int = 4) -> str:
    if not value:
        return ""
    return "•" * 8 + value[-keep:] if len(value) > keep * 2 else "•" * 8


def using_dev_secret() -> bool:
    return SETTINGS.SECRET_KEY.startswith(DEV_SECRET_PREFIX)
