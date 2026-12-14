"""The platform as an MCP server: read-only tools any MCP client (Claude, an agent, a script) can call.

    platform_mcp/
        server.py         the MCPServer and the registry that turns TOOLS into MCP tools
        tools/            the tools themselves: plain typed functions over the database, one module per area
        auth.py           Bearer-token gate (tokens from Settings → MCP access, stored hashed, revocable)
        app.py            the ASGI app main.py mounts at /platform/mcp, and its lifespan

Adding a tool: ``templates/mcp/platform_tool.py`` and ``docs/MCP_GUIDE.md``.
"""

from propdocs_api.platform_mcp.app import MCP_PATH, build_app, lifespan
from propdocs_api.platform_mcp.server import SERVER

__all__ = ["MCP_PATH", "SERVER", "build_app", "lifespan"]
