"""The second factor: something you have, besides the directory's password.

Best done in the directory, where one policy covers every application. When the directory says it checked one (``amr``
in an OpenID token, the authentication context in SAML), PropDocs asks for nothing more. When it says nothing and
``SECOND_FACTOR`` applies to the person, PropDocs asks for a code from an authenticator app (RFC 6238), set up at that
sign-in. Ten recovery codes, each good once, are for a lost phone; an administrator can also reset it.
"""

import base64
import secrets
import time
from datetime import UTC, datetime
from urllib.parse import quote

import segno
from cryptography.hazmat.primitives.hashes import SHA1
from cryptography.hazmat.primitives.twofactor import InvalidToken
from cryptography.hazmat.primitives.twofactor.totp import TOTP
from sqlalchemy.orm import Session

from propdocs_api.identity.setup_link import PROVIDER as SETUP
from propdocs_core import cache
from propdocs_core.config import SETTINGS
from propdocs_core.constants import Role, SecondFactorPolicy
from propdocs_core.crypto import decrypt_secret, encrypt_secret, hash_token, token_hashes
from propdocs_core.models import User, UserSession

STEP_SECONDS, DIGITS, SECRET_BYTES = 30, 6, 20
DRIFT_STEPS = 1  # a phone's clock may be half a minute off
TRIES, TRY_WINDOW_SECONDS = 5, 300
RECOVERY_CODES = 10
SET_UP, ENTER_CODE = "SET_UP", "ENTER_CODE"
BY_DIRECTORY, BY_CODE, BY_RECOVERY = "DIRECTORY", "CODE", "RECOVERY"
# What directories write when more than a password was checked.
_OIDC_CONTEXTS = frozenset({"phr", "phrh", "https://refeds.org/profile/mfa",
                            "http://schemas.openid.net/pape/policies/2007/06/multi-factor"})
_SAML_CONTEXTS = frozenset({"http://schemas.microsoft.com/claims/multipleauthn", "https://refeds.org/profile/mfa",
                            "urn:oasis:names:tc:SAML:2.0:ac:classes:TimeSyncToken",
                            "urn:oasis:names:tc:SAML:2.0:ac:classes:MobileTwoFactorContract"})


class SecondFactorError(ValueError):
    """A sentence for the person signing in."""


def proof_in_claims(claims: dict) -> str | None:
    """Whether an OpenID token says the directory checked a second factor."""
    methods = claims.get("amr") or []
    methods = {methods} if isinstance(methods, str) else set(methods)
    return BY_DIRECTORY if "mfa" in methods or claims.get("acr") in _OIDC_CONTEXTS else None


def proof_in_contexts(contexts: list[str]) -> str | None:
    """The same for SAML: the authentication context, or Microsoft's list of methods."""
    return BY_DIRECTORY if _SAML_CONTEXTS & set(contexts) else None


def missing_step(user: User, row: UserSession) -> str | None:
    """What this session still owes before it counts as signed in: SET_UP, ENTER_CODE or nothing."""
    if row.second_factor or row.provider == SETUP:  # the setup link needs a shell on the server: factor enough
        return None
    if user.totp_confirmed_at is not None:
        return ENTER_CODE  # someone who chose to have one is always asked
    policy = SETTINGS.SECOND_FACTOR
    wanted = policy == SecondFactorPolicy.EVERYONE or (policy == SecondFactorPolicy.ADMINS and user.role == Role.ADMIN)
    return SET_UP if wanted else None


def begin(user: User) -> dict:
    """A new secret, shown once as a QR code and as text. It counts only after a first correct code."""
    if user.totp_confirmed_at is not None:
        raise SecondFactorError("an authenticator app is already set up; an administrator can reset it")
    secret = secrets.token_bytes(SECRET_BYTES)
    user.totp_secret_encrypted = encrypt_secret(base64.b32encode(secret).decode())
    text = base64.b32encode(secret).decode()
    label = quote(f"PropDocs {SETTINGS.ORGANISATION}:{user.email}")
    uri = f"otpauth://totp/{label}?secret={text}&issuer={quote(f'PropDocs {SETTINGS.ORGANISATION}')}"
    return {"secret": text, "qr": segno.make(uri, error="m").svg_data_uri(scale=5, border=2)}


def _matching_step(user: User, code: str, now: float) -> int | None:
    # SHA-1 is what every authenticator app implements; in HMAC it is not weakened by collisions.
    totp = TOTP(base64.b32decode(decrypt_secret(user.totp_secret_encrypted or "")), DIGITS, SHA1(), STEP_SECONDS)
    current = int(now // STEP_SECONDS)
    for step in range(current - DRIFT_STEPS, current + DRIFT_STEPS + 1):
        try:
            totp.verify(code.encode(), step * STEP_SECONDS)
            return step
        except InvalidToken:
            continue
    return None


def _use_recovery(user: User, code: str) -> bool:
    """Spend a recovery code. The list is replaced, not edited, so the change is saved."""
    found = set(token_hashes(f"recovery:{code}")) & set(user.recovery_hashes or [])
    if found:
        user.recovery_hashes = [h for h in user.recovery_hashes or [] if h not in found]
    return bool(found)


def check(session: Session, user_id: int, code: str) -> tuple[str, list[str]]:
    """Check a code. Returns how it was proven and, the first time, the recovery codes to keep.

    The user's row is locked: the same code sent twice at once is accepted once."""
    if not cache.allow("second-factor", str(user_id), TRIES, TRY_WINDOW_SECONDS):
        raise SecondFactorError("too many attempts; wait five minutes and try again")
    user = session.get(User, user_id, with_for_update=True, populate_existing=True)
    code = "".join(code.split()).replace("-", "").upper()
    if user is None or not user.totp_secret_encrypted:
        raise SecondFactorError("set up your authenticator app first")
    if user.totp_confirmed_at is not None and _use_recovery(user, code):
        return BY_RECOVERY, []
    step = _matching_step(user, code, time.time()) if code.isdigit() and len(code) == DIGITS else None
    if step is None or step <= (user.totp_last_step or 0):
        raise SecondFactorError("that code is not right, or was already used; wait for the next one")
    user.totp_last_step = step
    if user.totp_confirmed_at is not None:
        return BY_CODE, []
    user.totp_confirmed_at = datetime.now(UTC)
    codes = [base64.b32encode(secrets.token_bytes(10)).decode() for _ in range(RECOVERY_CODES)]
    user.recovery_hashes = [hash_token(f"recovery:{c}") for c in codes]
    return BY_CODE, ["-".join(c[i:i + 4] for i in range(0, 16, 4)) for c in codes]


def reset(user: User) -> None:
    """Forget the app and the recovery codes. The person sets up a new one at the next sign-in."""
    user.totp_secret_encrypted = user.totp_confirmed_at = user.totp_last_step = user.recovery_hashes = None


