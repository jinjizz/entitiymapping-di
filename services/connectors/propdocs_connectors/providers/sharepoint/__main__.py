"""``python -m propdocs_connectors.providers.sharepoint``: the SharePoint MCP server."""

from propdocs_connectors.providers.sharepoint import SPEC
from propdocs_connectors.providers.standalone import serve
from propdocs_core.logs import configure_logging

if __name__ == "__main__":
    configure_logging("sharepoint-mcp")
    serve(SPEC)
