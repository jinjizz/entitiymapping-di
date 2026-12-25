"""Bearer-token gate in front of the platform MCP server.

Every request needs ``Authorization: Bearer pdr_…``, a token an administrator creates in Settings → AI tools.
Tokens are stored as a hash, can be revoked at once, end on a date, and record when they were last used.
"""

from anyio import to_thread
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from propdocs_api.identity.tokens import bearer, token_is_live
from propdocs_core.constants import TokenScope

UNAUTHORIZED = {"error": "a valid platform token is required (Settings → AI tools)"}


class BearerTokenGate:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            token = bearer(dict(scope.get("headers") or []).get(b"authorization", b"").decode("latin-1"))
            # On a thread: a database round trip here would hold up every other request of this process.
            if not await to_thread.run_sync(token_is_live, token, TokenScope.MCP):
                response = JSONResponse(UNAUTHORIZED, status_code=401, headers={"WWW-Authenticate": "Bearer"})
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
