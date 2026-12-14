"""Run one provider as its own MCP server: ``python -m propdocs_connectors.providers.<name>``.

The SharePoint and Google Drive providers are full MCP servers in their own right. Deploy one next to the
repository (in the tenant that owns it, behind its firewall) and PropDocs connects to it as "Any MCP server":
the repository's credentials never leave that deployment.

Tools: ``probe()``, ``list_files(source)``, ``fetch_file(source, rel_path)``, all read-only, in the shapes of
``propdocs_connectors.wire``. ``source`` must be the configured SOURCE_NAME.
"""

import logging

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import ValidationError
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from propdocs_connectors.errors import ToolError
from propdocs_connectors.providers.base import ProviderSpec, SourceProvider, StandaloneSettings
from propdocs_connectors.wire import file_listing, file_payload

LOG = logging.getLogger("connectors.standalone")
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=True)
MAX_FETCH_BYTES = 64 * 1024 * 1024


def create_server(provider: SourceProvider, source_name: str, title: str) -> MCPServer:
    server = MCPServer(name=f"propdocs-{provider.kind.lower().replace('_', '-')}", version="1.0.0",
                       instructions=f"Read-only {title} source '{source_name}' for PropDocs. "
                                    "Call probe, then list_files and fetch_file.")

    def checked(source: str) -> None:
        if source != source_name:
            raise ToolError(f"unknown source {source!r}; this server serves {source_name!r}")

    @server.tool(annotations=READ_ONLY)
    def probe() -> dict:
        """Authenticate and find the configured location. Returns the checks the console shows."""
        return {"source": source_name, "checks": [c.as_dict() for c in provider.probe()]}

    @server.tool(annotations=READ_ONLY)
    def list_files(source: str) -> dict:
        """List every PDF in the source, with size, sha256 and modification time.

        Args:
            source: The source name this server serves.
        """
        checked(source)
        return file_listing(source, provider.list_files())

    @server.tool(annotations=READ_ONLY)
    def fetch_file(source: str, rel_path: str) -> dict:
        """Return one file's bytes (base64) and their sha256.

        Args:
            source: The source name this server serves.
            rel_path: The file's rel_path from list_files.
        """
        checked(source)
        data = provider.read_bytes(rel_path)
        if len(data) > MAX_FETCH_BYTES:
            raise ToolError(f"file is {len(data)} bytes; limit is {MAX_FETCH_BYTES}")
        return file_payload(source, rel_path, data)

    return server


class BearerGate:
    def __init__(self, app: ASGIApp, token: str) -> None:
        self.app, self.expected = app, f"Bearer {token}".encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and dict(scope.get("headers") or []).get(b"authorization") != self.expected:
            await JSONResponse({"error": "unauthorized"}, status_code=401,
                               headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
            return
        await self.app(scope, receive, send)


def build_app(server: MCPServer, token: str) -> ASGIApp:
    app = server.streamable_http_app(stateless_http=True, json_response=True)
    return BearerGate(app, token) if token else app


def serve(spec: ProviderSpec) -> None:
    """Entry point used by each provider's ``__main__.py``."""
    import uvicorn

    if spec.standalone is None:
        raise SystemExit(f"{spec.title} cannot run as a standalone MCP server")
    settings = _load_settings(spec.standalone)
    if not settings.MCP_TOKEN:
        LOG.warning("MCP_TOKEN is empty: the server accepts unauthenticated requests (local experiments only)")
    config, secret = settings.provider_config()
    provider = spec.factory(config, secret)
    server = create_server(provider, settings.SOURCE_NAME, spec.title)
    uvicorn.run(build_app(server, settings.MCP_TOKEN), host=settings.MCP_HOST, port=settings.MCP_PORT)


def _load_settings(settings_class: type[StandaloneSettings]) -> StandaloneSettings:
    """Settings from the environment, or a one-line list of what is missing (not a traceback)."""
    try:
        return settings_class()
    except ValidationError as exc:
        prefix = settings_class.model_config.get("env_prefix", "")
        names = ", ".join(prefix + str(e["loc"][0]) if e["loc"] else e["msg"] for e in exc.errors())
        raise SystemExit(f"{settings_class.__name__}: missing or invalid environment variables: {names}") from None
