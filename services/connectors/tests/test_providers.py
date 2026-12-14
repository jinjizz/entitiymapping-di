"""SharePoint (Graph) and Google Drive providers against mocked vendor APIs.

In process: listing, real sha256, reads and errors. Standalone: each provider served as its own MCP server over
real HTTP, consumed by PropDocs' "Any MCP server" provider exactly as a deployment would.
"""

import hashlib
import json

import httpx
import pytest
from conftest import serving
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from propdocs_connectors.errors import SourceError
from propdocs_connectors.providers import CheckStatus, GoogleDriveProvider, RemoteMcpProvider, SharePointProvider
from propdocs_connectors.providers.standalone import build_app, create_server

PDF = b"%PDF-1.4 brochure for 98001-900240"
SP_CONFIG = {"tenant_id": "t", "client_id": "c", "site_url": "https://contoso.sharepoint.com/sites/Leasing",
             "library": "Documents", "folder": ""}


def _graph(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if "oauth2/v2.0/token" in url:
        return httpx.Response(200, json={"access_token": "tok", "expires_in": 3600})
    assert request.headers["Authorization"] == "Bearer tok"
    if url.endswith("/sites/contoso.sharepoint.com:/sites/Leasing"):
        return httpx.Response(200, json={"id": "site-1", "displayName": "Leasing"})
    if url.endswith("/sites/site-1/drives"):
        return httpx.Response(200, json={"value": [{"id": "drv", "name": "Documents"}]})
    if url.endswith("/drives/drv/root/children"):
        return httpx.Response(200, json={"value": [
            {"name": "Marketing", "folder": {}},
            {"name": "notes.docx", "file": {"mimeType": "application/msword"}, "size": 3}]})
    if url.endswith("/root:/Marketing:/children"):
        return httpx.Response(200, json={"value": [{"name": "flyer.pdf", "file": {"mimeType": "application/pdf"},
                                                    "size": len(PDF), "eTag": "v1",
                                                    "lastModifiedDateTime": "2026-12-01T10:00:00Z"}]})
    if url.endswith("/root:/Marketing/flyer.pdf:/content"):
        return httpx.Response(200, content=PDF)
    return httpx.Response(404)


def test_sharepoint_lists_pdfs_with_real_sha256() -> None:
    provider = SharePointProvider(SP_CONFIG, "secret", http=httpx.Client(transport=httpx.MockTransport(_graph)))
    files = list(provider.list_files())
    assert [f.rel_path for f in files] == ["Marketing/flyer.pdf"]
    assert files[0].sha256 == hashlib.sha256(PDF).hexdigest() and files[0].folder == "Marketing"
    assert provider.read_bytes("Marketing/flyer.pdf") == PDF


def test_sharepoint_missing_library_is_explained() -> None:
    provider = SharePointProvider({**SP_CONFIG, "library": "Leases"}, "secret",
                                http=httpx.Client(transport=httpx.MockTransport(_graph)))
    with pytest.raises(SourceError, match="library 'Leases' not found"):
        provider.probe()


def _service_account() -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption()).decode()
    return json.dumps({"type": "service_account", "client_email": "propdocs@proj.iam.gserviceaccount.com",
                       "private_key": pem})


def _drive(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if url.startswith("https://oauth2.googleapis.com/token"):
        return httpx.Response(200, json={"access_token": "g", "expires_in": 3600})
    if "alt=media" in url:
        return httpx.Response(200, content=PDF)
    if "/files?" in url and "root-folder" in request.url.params["q"]:
        return httpx.Response(200, json={"files": [
            {"id": "sub", "name": "Plans", "mimeType": "application/vnd.google-apps.folder"}]})
    if "/files?" in url and "'sub'" in request.url.params["q"]:
        return httpx.Response(200, json={"files": [
            {"id": "f1", "name": "site plan.pdf", "mimeType": "application/pdf", "size": str(len(PDF)),
             "sha256Checksum": hashlib.sha256(PDF).hexdigest(), "modifiedTime": "2026-12-02T09:00:00Z"}]})
    return httpx.Response(404)


def test_drive_walks_folders_and_uses_published_checksum() -> None:
    provider = GoogleDriveProvider({"folder_id": "root-folder"}, _service_account(),
                                 http=httpx.Client(transport=httpx.MockTransport(_drive)))
    files = list(provider.list_files())
    assert [f.rel_path for f in files] == ["Plans/site plan.pdf"]
    assert provider.read_bytes("Plans/site plan.pdf") == PDF


def test_drive_rejects_a_non_service_account_key() -> None:
    with pytest.raises(SourceError, match="service account"):
        GoogleDriveProvider({"folder_id": "x"}, json.dumps({"type": "authorized_user"}))


TOKEN = "standalone-test-token"


def _consume_over_mcp(provider, source: str) -> tuple[list[str], bytes]:  # noqa: ANN001
    """Serve ``provider`` as its own MCP server and read it the way PropDocs reads a remote MCP source."""
    server = create_server(provider, source, "test")
    with serving(build_app(server, TOKEN)) as base:
        remote = RemoteMcpProvider({"url": f"{base}/mcp", "remote_source": source}, TOKEN)
        assert [c.status for c in remote.probe()] == [CheckStatus.OK]
        paths = [f.rel_path for f in remote.list_files()]
        data = remote.read_bytes(paths[0])  # sha256 verified inside read_bytes
        with pytest.raises(SourceError, match="unknown source"):
            list(RemoteMcpProvider({"url": f"{base}/mcp", "remote_source": "other"}, TOKEN).list_files())
    return paths, data


def test_sharepoint_runs_as_its_own_mcp_server() -> None:
    provider = SharePointProvider(SP_CONFIG, "secret", http=httpx.Client(transport=httpx.MockTransport(_graph)))
    assert _consume_over_mcp(provider, "Leasing SharePoint") == (["Marketing/flyer.pdf"], PDF)


def test_google_drive_runs_as_its_own_mcp_server() -> None:
    provider = GoogleDriveProvider({"folder_id": "root-folder"}, _service_account(),
                                   http=httpx.Client(transport=httpx.MockTransport(_drive)))
    assert _consume_over_mcp(provider, "Marketing Drive") == (["Plans/site plan.pdf"], PDF)


def test_throttled_graph_calls_are_retried_with_retry_after() -> None:
    from propdocs_connectors.providers._http import get_with_backoff

    replies = iter([httpx.Response(429, headers={"Retry-After": "3"}), httpx.Response(503),
                    httpx.Response(200, json={"ok": True})])
    waits: list[float] = []
    client = httpx.Client(transport=httpx.MockTransport(lambda _: next(replies)))
    response = get_with_backoff(client, "https://graph.example/x", headers={}, sleep=waits.append)
    assert response.status_code == 200 and waits == [3.0, 2.0]
