"""ASGI wiring: the MCP app over streamable HTTP, gated by tokens, mounted by main.py at ``MCP_PATH``."""

from contextlib import AbstractAsyncContextManager

from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette

from propdocs_api.platform_mcp.auth import BearerTokenGate
from propdocs_api.platform_mcp.server import SERVER

MCP_PATH = "/platform"  # endpoint: /platform/mcp
ALLOWED_HOSTS = ["localhost:*", "127.0.0.1:*", "backend:*"]  # DNS-rebinding protection


def build_app() -> tuple[Starlette, BearerTokenGate]:
    """The MCP app (its lifespan runs the session manager) and the token-gated app to mount."""
    security = TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=ALLOWED_HOSTS,
                                         allowed_origins=[])
    app = SERVER.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True,
                                     transport_security=security)
    return app, BearerTokenGate(app)


def lifespan(app: Starlette) -> AbstractAsyncContextManager:
    return app.router.lifespan_context(app)
