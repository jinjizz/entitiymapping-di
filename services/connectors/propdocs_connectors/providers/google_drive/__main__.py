"""``python -m propdocs_connectors.providers.google_drive``: the Google Drive MCP server."""

from propdocs_connectors.providers.google_drive import SPEC
from propdocs_connectors.providers.standalone import serve
from propdocs_core.logs import configure_logging

if __name__ == "__main__":
    configure_logging("gdrive-mcp")
    serve(SPEC)
