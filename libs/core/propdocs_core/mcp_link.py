"""Calling the connectors service from the backend and the engine, with the service token and the request id.

Imported only by services that depend on ``mcp``; the core library itself does not."""

import httpx2
from mcp.client.client import Client
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client

from propdocs_core.observability import outgoing_headers


def connectors_client(url: str, timeout_seconds: float) -> Client:
    """An MCP client for our own connectors service. Use as an async context manager."""
    http: httpx2.AsyncClient = create_mcp_http_client(headers=outgoing_headers())
    return Client(streamable_http_client(url, http_client=http), read_timeout_seconds=timeout_seconds)
