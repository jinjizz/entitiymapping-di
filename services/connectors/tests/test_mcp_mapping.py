"""Any MCP server from the console: the egress guard, discovery, and a mapped third-party server end to end.

The "foreign" server below is shaped like an official vendor MCP server: its own tool names, its own result
shapes, base64 nested one level down, no sha256. With a mapping, PropDocs reads it like any other source.
"""

import base64
import json

import pytest
from conftest import serving
from mcp.server.mcpserver import MCPServer

from propdocs_connectors.egress import check_url
from propdocs_connectors.errors import SourceError
from propdocs_connectors.providers import CheckStatus, RemoteMcpProvider
from propdocs_connectors.providers.mcp_remote.discovery import discover

PDF = b"%PDF-1.4 rent roll 98103-000123"
VENDOR = MCPServer(name="vendor-dms")


@VENDOR.tool()
def search_documents(folder: str) -> dict:
    """Search a cabinet folder."""
    return {"results": [{"path": f"/{folder}/2024/rent roll.pdf", "bytes": len(PDF), "updated": 1733990400},
                        {"path": f"/{folder}/notes.docx", "bytes": 3, "updated": 1733990400}]}


@VENDOR.tool()
def download_document(id: str) -> dict:  # noqa: A002  (the vendor's argument name)
    """Download one document."""
    return {"data": {"b64": base64.b64encode(PDF).decode()}, "name": id}


MAPPING = {"list_tool": "search_documents", "list_args": {"folder": "{source}"}, "files_key": "results",
           "fetch_tool": "download_document", "fetch_args": {"id": "/{source}/{path}"},
           "content_key": "data.b64", "fields": {"rel_path": "path", "size_bytes": "bytes", "modified_at": "updated",
                                                  "sha256": ""}}


@pytest.mark.parametrize("url", ["http://169.254.169.254/latest", "http://metadata.google.internal/x",
                                 "http://10.1.2.3/mcp", "ftp://files.example/x", "http:///nohost"])
def test_egress_guard_refuses_metadata_private_and_odd_urls(url: str) -> None:
    with pytest.raises(SourceError):
        check_url(url)


def test_egress_guard_allows_public_and_listed_private_hosts() -> None:
    assert check_url("https://8.8.8.8/mcp") and check_url("http://127.0.0.1:8300/mcp")


def test_discover_suggests_a_mapping_for_a_foreign_server() -> None:
    with serving(VENDOR.streamable_http_app(stateless_http=True, json_response=True)) as base:
        report = discover(f"{base}/mcp", "")
    assert not report["speaks_contract"]
    assert {t["name"] for t in report["tools"]} == {"search_documents", "download_document"}
    suggested = report["suggested_mapping"]
    assert suggested["list_tool"] == "search_documents" and suggested["fetch_tool"] == "download_document"
    assert suggested["list_args"] == {"folder": "{source}"} and suggested["fetch_args"] == {"id": "{path}"}


def test_a_mapped_foreign_server_reads_like_any_source() -> None:
    with serving(VENDOR.streamable_http_app(stateless_http=True, json_response=True)) as base:
        config = {"url": f"{base}/mcp", "remote_source": "Leasing", "mapping": json.dumps(MAPPING)}
        provider = RemoteMcpProvider(config, "")
        assert [c.status for c in provider.probe()] == [CheckStatus.OK]
        files = list(provider.list_files())  # the .docx is filtered out; sha256 computed on read
        assert [f.rel_path for f in files] == ["Leasing/2024/rent roll.pdf"]
        assert files[0].folder == "Leasing/2024" and len(files[0].sha256) == 64
        assert provider.read_bytes("Leasing/2024/rent roll.pdf") == PDF

        unmapped = RemoteMcpProvider({"url": f"{base}/mcp", "remote_source": "Leasing"}, "")
        assert unmapped.probe()[0].status is CheckStatus.FAIL  # no list_files / fetch_file without a mapping
