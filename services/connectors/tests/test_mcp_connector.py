"""The connectors MCP server and the engine's McpConnector, end to end over a real HTTP transport."""

import socket
import threading
import time
from pathlib import Path

import anyio
import pytest
from mcp.client.client import Client

from propdocs_connectors.config import CONNECTOR_SETTINGS
from propdocs_connectors.server import SERVER

PDF_BYTES = b"%PDF-1.4\n% demo\n"


@pytest.fixture()
def share(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "SharePoint - Leasing" / "98103").mkdir(parents=True)
    (tmp_path / "SharePoint - Leasing" / "98103" / "lease.pdf").write_bytes(PDF_BYTES)
    (tmp_path / "SharePoint - Leasing" / "notes.txt").write_text("not a document")
    monkeypatch.setattr(CONNECTOR_SETTINGS, "CONNECTOR_ROOT", tmp_path)
    return tmp_path


def _call(tool: str, arguments: dict) -> tuple[bool, str]:
    async def run() -> tuple[bool, str]:
        async with Client(SERVER) as client:
            result = await client.call_tool(tool, arguments)
        return result.is_error, "".join(getattr(b, "text", "") for b in result.content)

    return anyio.run(run)


def test_tools_list_only_documents_and_reject_traversal(share: Path) -> None:
    is_error, text = _call("list_files", {"source": "SharePoint - Leasing"})
    assert not is_error and "98103/lease.pdf" in text and "notes.txt" not in text
    assert _call("fetch_file", {"source": "SharePoint - Leasing", "rel_path": "../../etc/passwd"})[0]
    assert _call("list_files", {"source": "nope"})[0]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_engine_reads_a_source_through_mcp_over_http(share: Path, tmp_path: Path) -> None:
    import uvicorn

    from propdocs_engine.connectors import McpConnector

    port = _free_port()
    app = SERVER.streamable_http_app(stateless_http=True, json_response=True)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    try:
        connector = McpConnector(f"http://127.0.0.1:{port}/mcp", "SharePoint - Leasing", tmp_path / "cache")
        files = list(connector.list_files())
        assert [f.rel_path for f in files] == ["98103/lease.pdf"]
        path = connector.local_path("98103/lease.pdf")
        assert path.read_bytes() == PDF_BYTES and path.name == f"{files[0].sha256}.pdf"
    finally:
        server.should_exit = True
        thread.join(timeout=5)
