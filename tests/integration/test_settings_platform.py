"""Settings platform: SSO (Entra, mocked directory), sign-in enforcement, website editor, connections, MCP."""

import json
import time
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

TENANT = "11111111-2222-3333-4444-555555555555"
CLIENT_ID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
ISSUER = f"https://login.microsoftonline.com/{TENANT}/v2.0"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
JWK = {**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key())), "kid": "k1"}
STATE: dict = {"nonce": "", "tid": TENANT, "email": "admin@northgate.example"}


def _directory(request: httpx.Request) -> httpx.Response:
    """A fake Entra tenant: discovery, keys and a token endpoint."""
    url = str(request.url)
    if url.endswith("/.well-known/openid-configuration"):
        return httpx.Response(200, json={"issuer": ISSUER, "authorization_endpoint": f"{ISSUER}/authorize",
                                         "token_endpoint": f"{ISSUER}/token", "jwks_uri": f"{ISSUER}/keys"})
    if url.endswith("/keys"):
        return httpx.Response(200, json={"keys": [JWK]})
    form = parse_qs(request.content.decode())
    if form.get("client_secret") != ["s3cret"]:
        return httpx.Response(401, json={"error": "invalid_client", "error_description": "AADSTS7000215 bad secret"})
    if form["grant_type"] == ["client_credentials"]:
        return httpx.Response(200, json={"access_token": "graph", "expires_in": 3600})
    now = int(time.time())
    token = jwt.encode({"iss": ISSUER, "aud": CLIENT_ID, "iat": now, "exp": now + 600, "nonce": STATE["nonce"],
                        "tid": STATE["tid"], "sub": "s-1", "oid": "o-1", "email": STATE["email"],
                        "name": "Northgate Admin"},
                       KEY, algorithm="RS256", headers={"kid": "k1"})
    return httpx.Response(200, json={"id_token": token, "access_token": "x"})


@pytest.fixture(scope="module")
def client() -> TestClient:
    from propdocs_api.identity import oidc
    from propdocs_api.main import APP
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    oidc._client = lambda: httpx.Client(transport=httpx.MockTransport(_directory))  # noqa: SLF001
    oidc._CACHE.clear()  # noqa: SLF001
    return TestClient(APP, follow_redirects=False)


ENTRA_FORM = {"config": {"tenant_id": TENANT, "client_id": CLIENT_ID}, "secret": "s3cret"}


def _sign_in(client: TestClient) -> httpx.Response:
    start = client.get("/api/auth/login/entra")
    assert start.status_code == 303
    query = parse_qs(urlparse(start.headers["location"]).query)
    assert query["code_challenge_method"] == ["S256"] and query["client_id"] == [CLIENT_ID]
    STATE["nonce"] = query["nonce"][0]
    return client.get("/api/auth/callback/entra", params={"code": "c", "state": query["state"][0]})


def test_sso_setup_test_enable_and_sign_in(client: TestClient) -> None:
    bad = client.post("/api/admin/platform/identity/entra/test", json={**ENTRA_FORM, "secret": "wrong"}).json()
    assert not bad["ok"] and any("bad secret" in c["message"] for c in bad["checks"])

    refused = client.put("/api/admin/platform/identity/entra", json={**ENTRA_FORM, "enabled": True})
    assert refused.status_code == 422  # never tested with this secret

    client.put("/api/admin/platform/identity/entra", json={**ENTRA_FORM, "enabled": False})
    good = client.post("/api/admin/platform/identity/entra/test", json={**ENTRA_FORM, "secret": None}).json()
    assert good["ok"], good
    view = client.put("/api/admin/platform/identity/entra", json={**ENTRA_FORM, "secret": None, "enabled": True})
    assert view.status_code == 200 and view.json()["enabled"]
    assert "s3cret" not in view.text and view.json()["secret_hint"].startswith("•")

    done = _sign_in(client)
    assert done.status_code == 303 and done.headers["location"].endswith("/")
    me = client.get("/api/auth/me").json()
    assert me["signed_in"] and me["user"]["email"] == "admin@northgate.example" and me["user"]["role"] == "ADMIN"


def test_other_tenant_is_refused(client: TestClient) -> None:
    other = TestClient(client.app, follow_redirects=False)
    STATE["tid"] = "99999999-2222-3333-4444-555555555555"
    try:
        result = _sign_in(other)
    finally:
        STATE["tid"] = TENANT
    assert "error=" in result.headers["location"]
    assert not other.get("/api/auth/me").json()["signed_in"]


def test_require_sign_in_locks_console(client: TestClient) -> None:
    anonymous = TestClient(client.app)
    assert anonymous.put("/api/admin/platform/access", json={"require_sign_in": True}).status_code == 409
    assert client.put("/api/admin/platform/access", json={"require_sign_in": True}).status_code == 200
    try:
        assert anonymous.get("/api/admin/metrics").status_code == 401
        assert anonymous.get("/api/listings/facets").status_code == 200  # public site unaffected
        assert client.get("/api/admin/platform/users").status_code == 200
    finally:
        client.put("/api/admin/platform/access", json={"require_sign_in": False})


def test_website_editor_draft_publish_restore(client: TestClient) -> None:
    pages = {p["id"]: p for p in client.get("/api/admin/site").json()}
    home = pages["home"]["draft"]
    bad = {**home, "hero": {**home["hero"], "headline": ""}}
    assert client.put("/api/admin/site/home/draft", json=bad).status_code == 422
    bad_email = {"contact": {**pages["company"]["draft"]["contact"], "email": "nope"},
                 "footer": pages["company"]["draft"]["footer"]}
    assert client.put("/api/admin/site/company/draft", json=bad_email).status_code == 422

    edited = {**home, "hero": {**home["hero"], "headline": "Space for what moves you."}}
    assert client.put("/api/admin/site/home/draft", json=edited).json()["has_unpublished"]
    assert client.get("/api/listings/site").json()["home"]["hero"]["headline"] != "Space for what moves you."
    assert client.post("/api/admin/site/home/publish").json()["version"] == 1
    assert client.get("/api/listings/site").json()["home"]["hero"]["headline"] == "Space for what moves you."
    revision = client.get("/api/admin/site/home/revisions").json()[0]
    assert client.post(f"/api/admin/site/home/revisions/{revision['id']}/restore").status_code == 200


def test_connections_need_a_passing_test(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from propdocs_api.routes import admin_connections

    kinds = {c["kind"] for c in client.get("/api/admin/connections/catalog").json()}
    assert {"SHAREPOINT", "GOOGLE_DRIVE", "MCP_REMOTE", "LOCAL_FOLDER"} <= kinds
    created = client.post("/api/admin/connections", json={
        "name": "Leasing SharePoint", "kind": "SHAREPOINT", "secret": "graph-secret",
        "config": {"tenant_id": TENANT, "client_id": CLIENT_ID, "site_url": "https://c.sharepoint.com/sites/L",
                   "library": "Documents"}}).json()
    assert "graph-secret" not in json.dumps(created) and not created["enabled"]
    assert client.put(f"/api/admin/connections/{created['id']}", json={"enabled": True}).status_code == 422
    monkeypatch.setattr(admin_connections, "_mcp", lambda tool, args: {"ok": True, "checks": [], "sample": []})
    assert client.post(f"/api/admin/connections/{created['id']}/test").json()["ok"]
    assert client.put(f"/api/admin/connections/{created['id']}", json={"enabled": True}).json()["enabled"]
    names = [c["name"] for c in client.get("/api/admin/connections").json()]
    assert "Leasing SharePoint" in names
    events = [e["action"] for e in client.get("/api/admin/platform/events").json()["items"]]
    assert {"CONNECTION_CREATED", "CONNECTION_TESTED", "SSO_UPDATED", "SIGN_IN"} <= set(events)


def test_platform_mcp_needs_a_token_and_answers(client: TestClient) -> None:
    import anyio
    from mcp.client.client import Client

    from propdocs_api.platform_mcp import SERVER

    assert client.post("/platform/mcp", json={}).status_code == 401
    token = client.post("/api/admin/platform/tokens", json={"label": "Analytics team"}).json()["token"]
    assert token.startswith("pdr_")
    listed = client.get("/api/admin/platform/tokens").json()
    assert listed and "token" not in listed[0]

    async def run() -> tuple[set[str], dict]:
        async with Client(SERVER) as mcp:
            tools = {t.name for t in (await mcp.list_tools()).tools}
            result = await mcp.call_tool("platform_health", {})
        return tools, json.loads("".join(getattr(b, "text", "") for b in result.content))

    tools, health = anyio.run(run)
    assert {"search_properties", "review_queue", "explain_document", "property_documents"} <= tools
    assert health["published_without_approval"] == 0
