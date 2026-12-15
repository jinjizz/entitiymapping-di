"""The console's view of the Airflow schedule: paged runs, plain-words schedules, and a clear answer without Airflow."""

import pytest
from fastapi.testclient import TestClient

from propdocs_core.config import SETTINGS


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from propdocs_api.main import APP

    monkeypatch.setattr(SETTINGS, "DEMO_LOGIN", False)
    return TestClient(APP)


def test_without_airflow_the_console_says_so(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "SCHEDULER", "engine")
    response = client.get("/api/admin/pipeline")
    assert response.status_code == 404 and "not the scheduler" in response.json()["detail"]


def test_runs_are_paged_and_schedules_are_in_words(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from propdocs_api.routes import admin_pipeline

    calls: list[tuple[str, dict]] = []

    def fake(path: str, method: str = "GET", json: dict | None = None, **params: object) -> dict:  # noqa: ARG001
        calls.append((path, params))
        if path == "/dags":
            return {"dags": [{"dag_id": "propdocs_pipeline", "is_paused": False, "timetable_summary": "*/15 * * * *"}]}
        return {"total_entries": 41, "dag_runs": [{"dag_run_id": "r1", "state": "success", "run_type": "scheduled"}]}

    monkeypatch.setattr(admin_pipeline, "_airflow", fake)
    pipelines = client.get("/api/admin/pipeline").json()["items"]
    assert pipelines[0]["schedule"] == "every 15 minutes"

    page = client.get("/api/admin/pipeline/propdocs_pipeline/runs", params={"page": 3, "page_size": 10}).json()
    assert page["total"] == 41 and page["page"] == 3 and page["items"][0]["state"] == "success"
    assert calls[-1][1]["offset"] == 20 and calls[-1][1]["limit"] == 10
    assert client.get("/api/admin/pipeline/someone_elses_dag/runs").status_code == 404
