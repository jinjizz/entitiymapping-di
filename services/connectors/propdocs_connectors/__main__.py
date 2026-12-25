"""Entry point: `python -m propdocs_connectors` serves the MCP tools over streamable HTTP."""

import uvicorn
from mcp.server.transport_security import TransportSecuritySettings

from propdocs_connectors.config import CONNECTOR_SETTINGS
from propdocs_connectors.server import SERVER
from propdocs_core.logs import configure_logging
from propdocs_core.observability import RequestTrace
from propdocs_core.preflight import require_safe_configuration
from propdocs_core.service_auth import ServiceGate

DRAIN_SECONDS = 60  # a large file being read when the container stops may finish


def build_app() -> RequestTrace:
    """The MCP endpoint behind the service token, with request ids and metrics around it."""
    security = TransportSecuritySettings(enable_dns_rebinding_protection=True,
                                         allowed_hosts=CONNECTOR_SETTINGS.ALLOWED_HOSTS, allowed_origins=[])
    app = SERVER.streamable_http_app(stateless_http=True, json_response=True, transport_security=security,
                                     host=CONNECTOR_SETTINGS.MCP_HOST)
    return RequestTrace(ServiceGate(app), "connectors")


if __name__ == "__main__":
    configure_logging("connectors")
    require_safe_configuration(console=False)
    uvicorn.run(build_app(), host=CONNECTOR_SETTINGS.MCP_HOST, port=CONNECTOR_SETTINGS.MCP_PORT, log_config=None,
                access_log=False, timeout_graceful_shutdown=DRAIN_SECONDS)
