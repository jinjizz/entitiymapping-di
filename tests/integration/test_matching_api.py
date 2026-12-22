"""Console settings, matcher registry and the orchestrator's internal API, through HTTP."""

import pytest
from fastapi.testclient import TestClient

from propdocs_core.config import SETTINGS

TOKEN = "test-orchestrator-token"


@pytest.fixture(scope="module")
def client() -> TestClient:
    from propdocs_api.main import APP

    return TestClient(APP)


def test_settings_are_editable_validated_and_resettable(client: TestClient) -> None:
    body = client.get("/api/admin/matching/settings").json()
    keys = {s["key"] for s in body["editable"]}
    assert {"AUTO_ACCEPT_THRESHOLD", "REVIEW_THRESHOLD", "TOP_K_CANDIDATES"} <= keys
    assert all(r["value"] in ("set", "not set") for r in body["readonly"] if r["key"].endswith(("KEY", "TOKEN")))

    changed = client.put("/api/admin/matching/settings", json={"values": {"TOP_K_CANDIDATES": 5}})
    assert changed.status_code == 200 and SETTINGS.TOP_K_CANDIDATES == 5
    assert client.put("/api/admin/matching/settings", json={"values": {"TOP_K_CANDIDATES": 99}}).status_code == 422
    clash = client.put("/api/admin/matching/settings", json={"values": {"REVIEW_THRESHOLD": 0.9}})
    assert clash.status_code == 422 and "lower" in clash.json()["detail"]
    assert client.put("/api/admin/matching/settings", json={"values": {"DATABASE_URL": 1}}).status_code == 422

    client.put("/api/admin/matching/settings", json={"values": {"TOP_K_CANDIDATES": None}})
    assert SETTINGS.TOP_K_CANDIDATES == 3
    events = client.get("/api/admin/platform/events").json()["items"]
    assert any(e["action"] == "SETTINGS_UPDATED" for e in events)


def test_matcher_registry_and_rollback(client: TestClient) -> None:
    body = client.get("/api/admin/matching/models").json()
    assert body["live"] in ("rules-v2", *(m["version"] for m in body["models"]))
    assert client.post("/api/admin/matching/models/fs-missing/activate").status_code == 404
    rolled = client.post("/api/admin/matching/models/rules-v2/activate").json()
    assert rolled["live"] == "rules-v2" and rolled["rescore_job_id"] > 0
    assert client.get("/api/admin/matching/models").json()["live"] == "rules-v2"


def test_internal_api_needs_the_service_token(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "SERVICE_TOKEN", "")
    assert client.post("/internal/jobs/QUALITY").status_code == 503
    monkeypatch.setattr(SETTINGS, "SERVICE_TOKEN", TOKEN)
    assert client.post("/internal/jobs/QUALITY").status_code == 401
    auth = {"Authorization": f"Bearer {TOKEN}"}
    assert client.post("/internal/jobs/NOPE", headers=auth).status_code == 400
    job = client.post("/internal/jobs/QUALITY", headers=auth)
    assert job.status_code == 201 and job.json()["status"] == "QUEUED"
    assert client.get(f"/internal/jobs/{job.json()['id']}", headers=auth).json()["kind"] == "QUALITY"
