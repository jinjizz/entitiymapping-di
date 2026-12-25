"""Being on the same network is not enough: the services ask each other for the token."""

import pytest
from fastapi.testclient import TestClient

from propdocs_core.config import SETTINGS, Settings
from propdocs_core.observability import outgoing_headers
from propdocs_core.preflight import problems

TOKEN = "a-service-token-of-some-length"


@pytest.fixture
def token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "SERVICE_TOKEN", TOKEN)


@pytest.mark.usefixtures("token")
def test_search_wants_the_token_and_health_does_not() -> None:
    from propdocs_search.main import APP

    search = TestClient(APP)
    assert search.get("/health/live").status_code == 200 and search.get("/metrics").status_code == 200
    for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": f"Basic {TOKEN}"}):
        assert search.post("/reindex", json={}, headers=headers).status_code == 401
    assert search.post("/no-such-page", headers=outgoing_headers()).status_code == 404  # past the door


@pytest.mark.usefixtures("token")
def test_connectors_want_the_token() -> None:
    from propdocs_connectors.__main__ import build_app

    with TestClient(build_app()) as connectors:
        assert connectors.get("/health/live").status_code == 200
        assert connectors.post("/mcp", json={}).status_code == 401
        assert connectors.post("/mcp", json={}, headers=outgoing_headers()).status_code != 401


def test_production_wants_a_token_in_every_service() -> None:
    bare = Settings(ENVIRONMENT="production", SERVICE_TOKEN="", SECRET_KEY="x" * 40)
    assert any("PDR_SERVICE_TOKEN" in p for p in problems(bare, console=False, secrets=False))


def test_the_platform_mcp_answers_to_its_public_name(monkeypatch: pytest.MonkeyPatch) -> None:
    from propdocs_api.platform_mcp.app import allowed_hosts

    monkeypatch.setattr(SETTINGS, "API_PUBLIC_URL", "https://api.propdocs.example")
    monkeypatch.setattr(SETTINGS, "MCP_ALLOWED_HOSTS", ["mcp.internal"])
    assert {"api.propdocs.example", "mcp.internal", "localhost:*"} <= set(allowed_hosts())
