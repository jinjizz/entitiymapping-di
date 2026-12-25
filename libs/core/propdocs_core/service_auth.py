"""The door between PropDocs services: a shared bearer token (``PDR_SERVICE_TOKEN``).

The connectors service can read every document and the search service can rebuild the index, so being on the same
network must not be enough to call them. Production refuses to start without a token (``preflight``); the demo may run
without one.
"""

import json
import secrets

from propdocs_core.config import SETTINGS

OPEN_PATHS = frozenset({"/health", "/health/live", "/health/ready", "/metrics"})


def token_accepted(authorization: str) -> bool:
    """Whether an Authorization header carries this installation's service token. Compared in constant time."""
    scheme, _, supplied = authorization.partition(" ")
    return scheme.lower() == "bearer" and bool(SETTINGS.SERVICE_TOKEN) and secrets.compare_digest(
        supplied.strip().encode(), SETTINGS.SERVICE_TOKEN.encode())


class ServiceGate:
    """ASGI wrapper: everything but health and metrics needs the service token, when one is set."""

    def __init__(self, app) -> None:  # noqa: ANN001  (an ASGI application)
        self.app = app

    async def __call__(self, scope, receive, send) -> None:  # noqa: ANN001
        if scope["type"] == "http" and SETTINGS.SERVICE_TOKEN and scope["path"] not in OPEN_PATHS:
            header = dict(scope["headers"]).get(b"authorization", b"").decode("latin-1")
            if not token_accepted(header):
                await send({"type": "http.response.start", "status": 401, "headers": [
                    (b"content-type", b"application/json"), (b"www-authenticate", b"Bearer")]})
                await send({"type": "http.response.body",
                            "body": json.dumps({"detail": "a valid service token is required"}).encode()})
                return
        await self.app(scope, receive, send)
