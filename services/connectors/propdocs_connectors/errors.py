"""The two failures this service reports. Both messages are written to be shown to an administrator.

Both subclass the MCP SDK's ``ToolError``: that is how the SDK tells an anticipated failure (the client gets the
message) from a crash (the client gets only "Error executing tool"). Anything else that escapes a tool is a bug.
"""

from mcp.server.mcpserver.exceptions import ToolError as AnticipatedToolError


class SourceError(AnticipatedToolError):
    """A repository refused the request or could not be reached (bad credentials, missing folder, 403...)."""


class ToolError(AnticipatedToolError):
    """A tool call that cannot be served as asked (unknown source, file over the size limit)."""
