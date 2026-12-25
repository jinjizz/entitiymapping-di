"""Tokens for machines: one per purpose, with an end date, revocable at once."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select

from propdocs_core.constants import TokenScope
from propdocs_core.crypto import hash_token, token_hashes
from propdocs_core.db import SESSION_FACTORY
from propdocs_core.models import ApiToken

NOTE_USE_EVERY = timedelta(minutes=1)  # "last used" to the minute is enough, and saves a write per call


def token_is_live(token: str, scope: TokenScope) -> bool:
    """True for a token of this scope that is neither revoked nor past its end. Notes that it was used."""
    if not token:
        return False
    now = datetime.now(UTC)
    right_scope = ApiToken.scope == scope
    if scope == TokenScope.MCP:
        right_scope = or_(right_scope, ApiToken.scope.is_(None))  # made before tokens had a scope
    with SESSION_FACTORY() as session:
        row = session.scalar(select(ApiToken).where(
            ApiToken.token_hash.in_(token_hashes(token)), ApiToken.revoked.is_(False), right_scope,
            or_(ApiToken.expires_at.is_(None), ApiToken.expires_at > now)))
        if row is None:
            return False
        used = row.last_used_at
        if used is None or now - (used if used.tzinfo else used.replace(tzinfo=UTC)) > NOTE_USE_EVERY:
            row.last_used_at = now
            row.token_hash = hash_token(token)  # follows a change of PDR_SECRET_KEY
            session.commit()
        return True


def bearer(authorization: str) -> str:
    """The token of an ``Authorization: Bearer`` header, or nothing."""
    scheme, _, token = authorization.partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""
