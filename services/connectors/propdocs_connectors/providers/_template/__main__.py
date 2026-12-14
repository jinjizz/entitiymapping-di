"""``python -m propdocs_connectors.providers.<name>``: this provider as its own MCP server."""

from propdocs_connectors.providers._template import SPEC
from propdocs_connectors.providers.standalone import serve
from propdocs_core.logs import configure_logging

if __name__ == "__main__":
    configure_logging("template-mcp")
    serve(SPEC)
