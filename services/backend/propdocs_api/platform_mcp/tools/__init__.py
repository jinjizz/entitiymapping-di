"""Every tool the platform MCP server offers, in the order clients see them.

A tool is a plain, typed, documented function that reads the database and returns JSON. Its docstring is what
the model reads to decide when to call it, so write it for that reader. To add one, copy
``templates/mcp/platform_tool.py`` into a module here and list the function below.
"""

from collections.abc import Callable

from propdocs_api.platform_mcp.tools.health import platform_health
from propdocs_api.platform_mcp.tools.properties import property_documents, search_properties
from propdocs_api.platform_mcp.tools.review import explain_document, review_queue

TOOLS: tuple[Callable[..., dict], ...] = (
    platform_health,
    search_properties,
    property_documents,
    review_queue,
    explain_document,
)
