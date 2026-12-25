"""How the engine reaches a source: directly (local folder) or through the connectors MCP server.

With ``PDR_CONNECTORS_MCP_URL`` set, every source is read through the MCP tools ``list_files`` and
``fetch_file``, so the engine needs no credentials and no mounted share: the connectors service owns access,
and its logs show every file read. Unset, the engine reads mounted folders directly (local development, tests).
"""

import base64
import hashlib
import json
import logging
import uuid
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import anyio

from propdocs_core.config import SETTINGS
from propdocs_core.connectors.base import SourceConnector, SourceFile
from propdocs_core.connectors.registry import build_connector as build_direct_connector
from propdocs_core.mcp_link import connectors_client
from propdocs_core.models import Source

LOG = logging.getLogger(__name__)


class ConnectorError(RuntimeError):
    """The connectors service refused a call or returned data that failed verification."""


def _call(url: str, tool: str, arguments: dict) -> dict:
    """Call one MCP tool and return its JSON result."""

    async def run() -> dict:
        async with connectors_client(url, SETTINGS.CONNECTOR_TIMEOUT_SECONDS) as client:
            result = await client.call_tool(tool, arguments)
        text = "".join(getattr(block, "text", "") for block in result.content)
        if result.is_error:
            raise ConnectorError(f"{tool} failed: {text}")
        return json.loads(text)

    return anyio.run(run)


class McpConnector:
    """A ``SourceConnector`` backed by the connectors MCP server.

    Downloads land in a content-addressed cache (``<cache>/<sha256>.pdf``), so a file is fetched once
    however many times it is re-processed, and every download is checked against the sha256 the server sent.
    """

    kind = "MCP"

    def __init__(self, url: str, source: str, cache_dir: Path) -> None:
        self.url, self.source, self.cache_dir = url, source, cache_dir
        self._sha_by_path: dict[str, str] = {}

    def list_files(self) -> Iterator[SourceFile]:
        listing = _call(self.url, "list_files", {"source": self.source})
        for item in listing["files"]:
            self._sha_by_path[item["rel_path"]] = item["sha256"]
            yield SourceFile(rel_path=item["rel_path"], folder=item["folder"], file_name=item["file_name"],
                             size_bytes=item["size_bytes"], sha256=item["sha256"],
                             modified_at=datetime.fromisoformat(item["modified_at"]))

    def local_path(self, rel_path: str) -> Path:
        known = self._sha_by_path.get(rel_path)
        if known and (cached := self.cache_dir / f"{known}.pdf").exists():
            return cached
        payload = _call(self.url, "fetch_file", {"source": self.source, "rel_path": rel_path})
        data = base64.b64decode(payload["content_base64"])
        if hashlib.sha256(data).hexdigest() != payload["sha256"]:
            raise ConnectorError(f"sha256 mismatch for {self.source}/{rel_path}")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        target = self.cache_dir / f"{payload['sha256']}.pdf"
        partial = target.with_suffix(f".{uuid.uuid4().hex[:8]}.part")
        partial.write_bytes(data)
        partial.replace(target)  # in one step: a worker killed half way must not leave half a file behind
        return target


def build_connector(source: Source) -> SourceConnector:
    """The connector for a source, honouring ``PDR_CONNECTORS_MCP_URL``.

    The MCP source name is the source's folder name, which is how the connectors service names its sources.
    """
    if SETTINGS.CONNECTORS_MCP_URL:
        return McpConnector(SETTINGS.CONNECTORS_MCP_URL, Path(source.root).name, SETTINGS.CONNECTOR_CACHE_DIR)
    return build_direct_connector(source)
