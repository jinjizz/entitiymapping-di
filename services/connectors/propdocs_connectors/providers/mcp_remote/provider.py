"""Any MCP server as a document source.

A server that speaks the PropDocs contract (``list_files`` / ``fetch_file``, shapes in ``wire.py``) works as is:
the standalone SharePoint and Drive servers, ``templates/mcp/source_server``. Any other MCP server works through
a ``ToolMapping`` the administrator sets in the console (see ``mapping.py``). Every URL passes the egress guard.
"""

import base64
import hashlib
import json
from collections.abc import Awaitable, Callable, Iterator
from datetime import UTC, datetime
from typing import Any, TypeVar

import anyio
from mcp.client.client import Client
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client

from propdocs_connectors.egress import check_url
from propdocs_connectors.errors import SourceError
from propdocs_connectors.providers._http import is_pdf
from propdocs_connectors.providers.base import Check
from propdocs_connectors.providers.mcp_remote.mapping import ToolMapping, pick
from propdocs_core.connectors.base import SourceFile

READ_TIMEOUT_SECONDS = 60
T = TypeVar("T")


class RemoteMcpProvider:
    kind = "MCP_REMOTE"

    def __init__(self, config: dict, secret: str) -> None:
        self.url = check_url(config["url"])
        self.remote_source = config.get("remote_source", "")
        self.mapping = ToolMapping.from_config(config.get("mapping"))
        self._headers = {"Authorization": f"Bearer {secret}"} if secret else {}
        self._sha256: dict[str, str] = {}

    # -- contract ---------------------------------------------------------------------------------------------

    def probe(self) -> list[Check]:
        names = {tool.name for tool in self.list_tools()}
        missing = self.mapping.tools - names
        if missing:
            return [Check.fail("contract", f"server is missing tools: {', '.join(sorted(missing))}")]
        how = "speaks the PropDocs contract" if self.mapping.is_contract else \
            f"mapped: {self.mapping.list_tool} lists, {self.mapping.fetch_tool} reads"
        return [Check.ok("contract", f"Server offers {len(names)} tools; {how}.")]

    def list_files(self) -> Iterator[SourceFile]:
        result = self._call(self.mapping.list_tool, self.mapping.list_arguments(self.remote_source))
        for item in self.mapping.files(result):
            rel_path = str(self.mapping.field_of(item, "rel_path") or "").lstrip("/")
            if not rel_path or not is_pdf(rel_path):
                continue
            digest = self.mapping.field_of(item, "sha256")
            size = self.mapping.field_of(item, "size_bytes")
            if not digest or size is None:
                data = self.read_bytes(rel_path)
                digest, size = digest or hashlib.sha256(data).hexdigest(), len(data) if size is None else size
            folder, _, name = rel_path.rpartition("/")
            yield SourceFile(rel_path=rel_path, folder=folder, file_name=name, size_bytes=int(size),
                             sha256=str(digest), modified_at=_when(self.mapping.field_of(item, "modified_at")))

    def read_bytes(self, rel_path: str) -> bytes:
        payload = self._call(self.mapping.fetch_tool, self.mapping.fetch_arguments(self.remote_source, rel_path))
        encoded = pick(payload, self.mapping.content_key)
        if not isinstance(encoded, str):
            raise SourceError(f"{self.mapping.fetch_tool} returned no base64 content at {self.mapping.content_key!r}")
        data = base64.b64decode(encoded)
        claimed = pick(payload, "sha256") if self.mapping.is_contract else None
        if claimed and hashlib.sha256(data).hexdigest() != claimed:
            raise SourceError(f"sha256 mismatch for {rel_path} from the remote server")
        return data

    # -- MCP client -------------------------------------------------------------------------------------------

    def list_tools(self) -> list:
        return self._session(lambda client: client.list_tools()).tools

    def _call(self, tool: str, arguments: dict) -> Any:
        result = self._session(lambda client: client.call_tool(tool, arguments))
        text = "".join(getattr(block, "text", "") for block in result.content)
        if result.is_error:
            raise SourceError(f"{tool} failed on the remote server: {text[:200]}")
        structured = getattr(result, "structured_content", None)
        if structured is not None and not text:
            return structured
        try:
            return json.loads(text)
        except ValueError as exc:
            raise SourceError(f"{tool} did not return JSON") from exc

    def _session(self, work: Callable[[Client], Awaitable[T]]) -> T:
        """Open one MCP session, run ``work`` in it, close it. Providers are called from sync code."""

        async def run() -> T:
            transport = streamable_http_client(self.url, http_client=create_mcp_http_client(headers=self._headers))
            async with Client(transport, read_timeout_seconds=READ_TIMEOUT_SECONDS) as client:
                return await work(client)

        return anyio.run(run)


def _when(value: Any) -> datetime:
    """ISO 8601 text or epoch seconds; now when the server publishes no time."""
    if isinstance(value, int | float):
        return datetime.fromtimestamp(value, UTC)
    if isinstance(value, str) and value:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    return datetime.now(UTC)
