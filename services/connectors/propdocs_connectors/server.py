"""Connectors MCP server: the document repositories PropDocs ingests, exposed as read-only MCP tools.

    list_sources()                 the repositories this server can reach
    list_files(source)             file metadata (path, size, sha256, modified) and a sync cursor
    fetch_file(source, rel_path)   file bytes (base64) with their sha256, so the caller can verify them
    test_source(source)            the console's connection test; read-only
    discover_server(url, token)    the tools another MCP server offers, and a suggested mapping onto the contract

Clients: the PropDocs engine (``McpConnector``), the backend (connection tests), an Airflow task, or an AI
assistant an operator points at it. Each tool is a thin shell: resolve the source, call the provider, log the call.

Run: ``python -m propdocs_connectors`` (streamable HTTP on :8200, endpoint /mcp, health at /health).
"""

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from propdocs_connectors.call_log import logged_call
from propdocs_connectors.config import CONNECTOR_SETTINGS
from propdocs_connectors.connection_check import check_stored
from propdocs_connectors.errors import ToolError
from propdocs_connectors.providers.mcp_remote.discovery import discover
from propdocs_connectors.sources import all_sources, get_source
from propdocs_connectors.wire import file_listing, file_payload
from propdocs_core import observability

SERVER = MCPServer(
    name="propdocs-connectors",
    version="1.1.0",
    instructions="Read-only access to the document repositories PropDocs ingests (SharePoint, Drive, shares, "
                 "other MCP servers). Call list_sources first; every call is logged.",
)
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=True)


@SERVER.tool(annotations=READ_ONLY)
def list_sources() -> dict:
    """List the document repositories this server can read, with their kind."""
    with logged_call("list_sources") as result:
        sources = [{"source": name, "kind": provider.kind} for name, provider in all_sources().items()]
        result["sources"] = len(sources)
        return {"sources": sources}


@SERVER.tool(annotations=READ_ONLY)
def list_files(source: str) -> dict:
    """List every PDF in a source.

    Args:
        source: Source name from list_sources.

    Returns:
        {"source", "files": [{rel_path, folder, file_name, size_bytes, sha256, modified_at}], "cursor"}, where
        cursor is the newest modification time.
    """
    with logged_call("list_files", source=source) as result:
        listing = file_listing(source, get_source(source).list_files())
        result["files"] = len(listing["files"])
        return listing


@SERVER.tool(annotations=READ_ONLY)
def fetch_file(source: str, rel_path: str) -> dict:
    """Return one file's bytes, base64-encoded, with their sha256.

    Args:
        source: Source name from list_sources.
        rel_path: The file's rel_path from list_files.
    """
    with logged_call("fetch_file", source=source, rel_path=rel_path) as result:
        data = get_source(source).read_bytes(rel_path)
        if len(data) > CONNECTOR_SETTINGS.MAX_FETCH_BYTES:
            raise ToolError(f"file is {len(data)} bytes; limit is {CONNECTOR_SETTINGS.MAX_FETCH_BYTES}")
        result["bytes"] = len(data)
        return file_payload(source, rel_path, data)


@SERVER.tool(annotations=READ_ONLY)
def test_source(source: str) -> dict:
    """Test a connection saved in the console: authenticate, find the location, list files, read three.

    Args:
        source: The connection's name.

    Returns:
        {"ok", "checks": [{id, status: OK|WARN|FAIL, message}], "sample": [{rel_path, size_bytes, verified}]}
    """
    with logged_call("test_source", source=source) as result:
        report = check_stored(source)
        result["ok"] = report["ok"]
        return report


@SERVER.tool(annotations=READ_ONLY)
def discover_server(url: str, token: str = "") -> dict:
    """List the tools another MCP server offers and suggest how they map onto list_files / fetch_file.

    Args:
        url: The server's streamable HTTP endpoint. Must pass the egress guard.
        token: Optional Bearer token for that server. Never logged.

    Returns:
        {"tools": [{name, description, arguments, read_only}], "speaks_contract", "suggested_mapping"}
    """
    with logged_call("discover_server", url=url) as result:
        report = discover(url, token)
        result["tools"] = len(report["tools"])
        return report


@SERVER.custom_route("/health", methods=["GET"])
async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "root": str(CONNECTOR_SETTINGS.CONNECTOR_ROOT),
                         "sources": len(all_sources())})


@SERVER.custom_route("/health/live", methods=["GET"])
async def live(_: Request) -> JSONResponse:
    """The process answers. Says nothing about sources, so one being down never restarts this service."""
    return JSONResponse({"status": "ok"})


@SERVER.custom_route("/metrics", methods=["GET"])
async def metrics(_: Request) -> Response:
    body, content_type = observability.render()
    return Response(body, headers={"Content-Type": content_type})

