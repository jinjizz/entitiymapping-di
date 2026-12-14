"""Entry point: `python -m propdocs_connectors` serves the MCP tools over streamable HTTP."""

import anyio
from mcp.server.transport_security import TransportSecuritySettings

from propdocs_connectors.config import CONNECTOR_SETTINGS
from propdocs_connectors.server import SERVER
from propdocs_core.logs import configure_logging

if __name__ == "__main__":
    configure_logging("connectors")
    security = TransportSecuritySettings(enable_dns_rebinding_protection=True,
                                         allowed_hosts=CONNECTOR_SETTINGS.ALLOWED_HOSTS, allowed_origins=[])
    anyio.run(lambda: SERVER.run_streamable_http_async(
        host=CONNECTOR_SETTINGS.MCP_HOST, port=CONNECTOR_SETTINGS.MCP_PORT, stateless_http=True,
        json_response=True, transport_security=security))
