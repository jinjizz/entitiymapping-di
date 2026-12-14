"""Any MCP server: one that speaks the source contract as is (the standalone SharePoint and Drive servers,
``templates/mcp/source_server``), or any other through a tool mapping set in the console (``mapping.py``)."""

from propdocs_connectors.providers.base import ProviderSpec
from propdocs_connectors.providers.mcp_remote.provider import RemoteMcpProvider
from propdocs_core.constants import SourceKind

SPEC = ProviderSpec(kind=SourceKind.MCP_REMOTE, title="Any MCP server", factory=RemoteMcpProvider)

__all__ = ["SPEC", "RemoteMcpProvider"]
