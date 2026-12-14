"""The platform MCP server and its tool registry.

Tools are plain functions (see ``tools/``); this module is the only place that makes them MCP tools. Every
tool is registered read-only: nothing reachable over MCP can approve, publish or change a document. Decisions
stay in the console, with a person, in the audit log. ``tests/integration/test_mcp_contracts.py`` enforces it.
"""

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from propdocs_api.platform_mcp.tools import TOOLS

SERVER_NAME = "propdocs-platform"
SERVER_VERSION = "1.1.0"
INSTRUCTIONS = (
    "Read-only view of PropDocs: properties, their documents, the review queue and why the engine decided what it "
    "did. Start with platform_health or search_properties; use explain_document for evidence. Decisions are made "
    "by people in the console, never through this server."
)
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)


def create_server() -> MCPServer:
    server = MCPServer(name=SERVER_NAME, version=SERVER_VERSION, instructions=INSTRUCTIONS)
    for tool in TOOLS:
        server.add_tool(tool, annotations=READ_ONLY)
    return server


SERVER = create_server()
