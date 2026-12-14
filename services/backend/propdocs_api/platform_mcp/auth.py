"""Bearer-token gate in front of the platform MCP server.

Every request needs ``Authorization: Bearer pdr_…``, a token an administrator creates in Settings → MCP access.
Tokens are stored as a hash, can be revoked at once, and record when they were last used.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from propdocs_core.crypto import hash_token
from propdocs_core.db import SESSION_FACTORY
from propdocs_core.models import ApiToken

UNAUTHORIZED = {"error": "a valid platform token is required (Settings → MCP access)"}


class BearerTokenGate:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and not token_is_live(_bearer(scope)):
            response = JSONResponse(UNAUTHORIZED, status_code=401, headers={"WWW-Authenticate": "Bearer"})
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


def token_is_live(token: str) -> bool:
    """True for an unrevoked token; marks it used."""
    if not token:
        return False
    with SESSION_FACTORY() as session:
        row = session.scalar(select(ApiToken).where(ApiToken.token_hash == hash_token(token),
                                                    ApiToken.revoked.is_(False)))
        if row is None:
            return False
        row.last_used_at = datetime.now(UTC)
        session.commit()
        return True


def _bearer(scope: Scope) -> str:
    header = dict(scope.get("headers") or []).get(b"authorization", b"").decode()
    scheme, _, token = header.partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""
