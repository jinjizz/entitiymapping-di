"""Platform behaviour: listing search and facets, search fallback, engine job claiming, identity, health."""

import pytest
from fastapi.testclient import TestClient

from propdocs_core.config import SETTINGS


@pytest.fixture(scope="module")
def client() -> TestClient:
    from propdocs_api.main import APP
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    run_pipeline()
    return TestClient(APP)


def _items(client: TestClient, **params) -> dict:
    return client.get("/api/listings/properties", params={"page_size": 200, **params}).json()


def test_listing_filters_and_sort(client: TestClient) -> None:
    facets = client.get("/api/listings/facets").json()
    city = facets["cities"][0]
    by_city = _items(client, city=city["city"])
    assert by_city["total"] == city["count"]
    assert {i["city"] for i in by_city["items"]} == {city["city"]}

    sized = _items(client, min_sqft=2000, max_sqft=3500)
    assert sized["items"] and all(2000 <= i["building_sqft"] <= 3500 for i in sized["items"])

    largest = _items(client, sort="SIZE_DESC")["items"]
    assert [i["building_sqft"] for i in largest] == sorted((i["building_sqft"] for i in largest), reverse=True)

    with_docs = _items(client, has_docs=True)
    assert with_docs["total"] == facets["properties_with_documents"]
    assert all(i["published_documents"] > 0 for i in with_docs["items"])


def test_listing_search_falls_back_to_sql_when_search_service_is_down(
    client: TestClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert client.get("/api/listings/properties").headers["X-Search-Backend"] == "DB"
    monkeypatch.setattr(SETTINGS, "SEARCH_SERVICE_URL", "http://127.0.0.1:1")
    monkeypatch.setattr(SETTINGS, "SEARCH_TIMEOUT_SECONDS", 0.5)
    response = client.get("/api/listings/properties", params={"q": "Seattle"})
    assert response.status_code == 200
    assert response.headers["X-Search-Backend"] == "DB"
    assert response.json()["total"] > 0
    assert client.get("/api/admin/system").json()["search"]["healthy"] is False


def test_api_only_enqueues_jobs(client: TestClient) -> None:
    job = client.post("/api/admin/jobs/PIPELINE").json()
    assert job["status"] == "QUEUED"  # the API never runs pipeline code; the engine claims it


def test_engine_claims_each_job_once_and_heartbeats(client: TestClient) -> None:
    from propdocs_core.constants import JobKind, JobStatus
    from propdocs_core.db import session_scope
    from propdocs_core.jobs import enqueue_job
    from propdocs_core.models import EngineHeartbeat, Job
    from propdocs_engine import queue
    from propdocs_engine.worker import EngineWorker

    job_id = enqueue_job(JobKind.RESOLVE)
    worker = EngineWorker()
    while (claimed := queue.claim_job(worker.worker_id)) and claimed[0].id != job_id:
        pass  # drain jobs queued by earlier tests
    assert claimed == (queue.Claim(job_id, attempt=1), JobKind.RESOLVE)
    assert queue.claim_job(worker.worker_id) is None
    worker.current_job = job_id
    worker.heartbeat()
    with session_scope() as session:
        assert session.get(Job, job_id).status == JobStatus.RUNNING
        assert session.get(EngineHeartbeat, worker.worker_id).current_job_id == job_id


def test_actor_header_is_recorded_in_audit(client: TestClient) -> None:
    row = client.get("/api/admin/documents", params={"status": "NEEDS_REVIEW", "page_size": 1}).json()["items"][0]
    detail = client.post(f"/api/admin/documents/{row['id']}/assign", json={},
                         headers={"X-Actor": "auditor@test"}).json()
    assert detail["audit"][-1]["actor"] == "auditor@test"


def test_system_status_reports_every_service(client: TestClient) -> None:
    status = client.get("/api/admin/system").json()
    assert set(status) >= {"api", "database", "engine", "search"}
    assert status["database"]["healthy"] is True
    assert status["engine"]["mode"] == "WORKER"
    assert status["search"]["backend"] == "DB"  # no search service configured in tests


def test_admin_coverage_and_sources(client: TestClient) -> None:
    coverage = client.get("/api/admin/properties/coverage", params={"gaps_only": True}).json()
    assert coverage["total"] > 0 and all(r["published_documents"] == 0 for r in coverage["items"])
    sources = client.get("/api/admin/sources").json()
    assert len(sources) == 2 and sum(s["documents"] for s in sources) == 300
