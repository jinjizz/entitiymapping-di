"""The Runs page: the same run in the same words whoever keeps the schedule, and a clear answer when it stops."""

from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from propdocs_core.config import SETTINGS
from propdocs_core.constants import DocStatus, JobKind, JobStatus
from propdocs_core.db import session_scope
from propdocs_core.jobs import enqueue_job
from propdocs_core.models import Document, Job, JobPart, Run, Source

TOKEN = "test-service-token"
DAG = "propdocs_pipeline"


@pytest.fixture(scope="module", autouse=True)
def _seeded() -> Iterator[None]:
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    run_pipeline()
    yield
    seed_all()
    run_pipeline()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from propdocs_api.main import APP
    from propdocs_api.services import airflow

    monkeypatch.setattr(SETTINGS, "DEMO_LOGIN", False)
    monkeypatch.setattr(SETTINGS, "SERVICE_TOKEN", TOKEN)
    monkeypatch.setattr(SETTINGS, "SCHEDULER", "engine")
    monkeypatch.setattr(SETTINGS, "AIRFLOW_URL", "")
    airflow.forget()
    with session_scope() as session:
        for table in (JobPart, Job, Run):
            session.execute(delete(table))
    return TestClient(APP)


class FakeAirflow:
    """Airflow's REST API as far as the console uses it, password included."""

    def __init__(self, password: str = "") -> None:
        self.password, self.paused, self.down = password, False, False
        self.runs: list[dict] = []
        self.sign_ins = 0

    def request(self, method: str, url: str, **kwargs: object) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("refused")
        request = httpx.Request(method, url)
        if url.endswith("/auth/token"):
            self.sign_ins += 1
            good = kwargs["json"]["password"] == self.password
            return httpx.Response(201 if good else 401, json={"access_token": f"t{self.sign_ins}"}, request=request)
        if self.password and (kwargs.get("headers") or {}).get("Authorization") != f"Bearer t{self.sign_ins}":
            return httpx.Response(401, json={}, request=request)
        dag = {"dag_id": DAG, "is_paused": self.paused, "timetable_summary": "*/15 * * * *",
               "next_dagrun_run_after": "2030-01-01T00:15:00Z"}
        if method == "PATCH":
            self.paused = kwargs["json"]["is_paused"]
            return httpx.Response(200, json={"is_paused": self.paused}, request=request)
        if method == "POST":
            self.runs.insert(0, {"dag_run_id": kwargs["json"]["dag_run_id"], "state": "queued"})
            return httpx.Response(200, json=self.runs[0], request=request)
        if url.endswith("/dagRuns"):
            return httpx.Response(200, json={"dag_runs": self.runs}, request=request)
        if url.endswith("/dags"):
            return httpx.Response(200, json={"dags": [dag, {**dag, "dag_id": "propdocs_learning"}]}, request=request)
        return httpx.Response(200, json=dag, request=request)


@pytest.fixture
def fake_airflow(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> FakeAirflow:  # noqa: ARG001
    from propdocs_api.routes import admin_runs

    fake = FakeAirflow(password="secret")
    monkeypatch.setattr(admin_runs, "_workers_online", lambda _session: 1)
    monkeypatch.setattr(httpx, "request", fake.request)
    monkeypatch.setattr(httpx, "post", lambda url, **kwargs: fake.request("POST", url, **kwargs))
    monkeypatch.setattr(SETTINGS, "SCHEDULER", "airflow")
    monkeypatch.setattr(SETTINGS, "AIRFLOW_URL", "http://airflow:8080")
    monkeypatch.setattr(SETTINGS, "AIRFLOW_PASSWORD", "secret")
    return fake


def _work(job_id: int) -> None:
    from propdocs_engine.jobs import run_job

    with session_scope() as session:
        kind = JobKind(session.get(Job, job_id).kind)
    run_job(job_id, kind)


def _latest(client: TestClient, pipeline: str = "documents") -> dict:
    return client.get("/api/admin/runs", params={"pipeline": pipeline}).json()["items"][0]


def _airflow_step(client: TestClient, kind: str, run_id: str = "scheduled__1") -> int:
    response = client.post(f"/internal/jobs/{kind}", json={"dag_id": DAG, "run_id": run_id, "scheduled": True},
                           headers={"Authorization": f"Bearer {TOKEN}"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_run_now_does_every_step_and_says_what_happened(client: TestClient) -> None:
    assert client.post("/api/admin/runs/documents", headers={"X-Actor": "asha@example.com"}).json()["by"] == "engine"
    waiting = _latest(client)
    assert waiting["state"] == "running" and {s["state"] for s in waiting["steps"]} == {"waiting"}
    assert client.post("/api/admin/runs/documents").status_code == 409  # one at a time

    with session_scope() as session:
        job_id = session.scalar(select(Job.id))
    _work(job_id)
    run = _latest(client)
    assert run["state"] == "succeeded" and run["summary"] == "Nothing new" and run["started_by"] == "asha@example.com"
    assert [s["key"] for s in run["steps"]] == ["INGEST", "RESOLVE", "QUALITY", "CATALOG"]
    assert run["steps"][0]["summary"] == "No new files" and "passed" in run["steps"][2]["summary"]
    changed = client.get("/api/admin/runs", params={"hide_quiet": True}).json()["total"]
    assert changed == bool(run["steps"][2]["attention"])  # nothing new, and nothing to look at: hidden
    assert client.get("/api/admin/matching/quality").json()["checks"]  # the Matching page finds checks inside a run


def test_airflows_steps_are_one_run_and_a_retry_joins_the_work(client: TestClient, fake_airflow: FakeAirflow) -> None:
    fake_airflow.runs = [{"dag_run_id": "scheduled__1", "state": "running"}]
    first = _airflow_step(client, "INGEST")
    assert _airflow_step(client, "INGEST") == first  # Airflow lost track and asked again: same job
    _work(first)
    between = _latest(client)
    assert between["state"] == "running" and [s["state"] for s in between["steps"]] == ["done", *["waiting"] * 3]
    for kind in ("RESOLVE", "QUALITY", "CATALOG"):
        _work(_airflow_step(client, kind))
    page = client.get("/api/admin/runs").json()
    assert page["total"] == 1 and page["items"][0]["state"] == "succeeded"
    assert page["items"][0]["trigger"] == "SCHEDULE"


def test_a_failed_step_is_retrying_until_airflow_gives_up(client: TestClient, fake_airflow: FakeAirflow) -> None:
    fake_airflow.runs = [{"dag_run_id": "scheduled__1", "state": "running"}]
    job_id = _airflow_step(client, "RESOLVE")
    with session_scope() as session:
        job = session.get(Job, job_id)
        job.status, job.message = JobStatus.FAILED, "database restarted"
    run = _latest(client)
    assert run["state"] == "running" and run["steps"][1]["state"] == "retrying" and run["problem"] is None

    from propdocs_api.services import airflow

    fake_airflow.runs[0]["state"] = "failed"
    airflow.forget()
    problem = _latest(client)["problem"]
    assert "did not finish" in problem["title"] and problem["detail"] == "database restarted" and problem["fix"]


def test_the_console_signs_in_to_airflow_and_again_when_the_token_ends(client: TestClient,
                                                                      fake_airflow: FakeAirflow) -> None:
    schedule = client.get("/api/admin/runs/schedule").json()
    assert schedule["scheduler"] == "airflow" and schedule["pipelines"][0]["schedule"] == "every 15 minutes"
    fake_airflow.sign_ins += 5  # every token handed out so far stops working
    assert client.get("/api/admin/runs/schedule").json()["pipelines"][0]["next_run"]


def test_a_wrong_password_is_explained(client: TestClient, fake_airflow: FakeAirflow) -> None:
    fake_airflow.password = "something else"
    assert "Settings, Configuration" in client.get("/api/admin/runs/schedule").json()["problem"]


def test_run_now_goes_through_airflow_unless_it_is_paused_or_down(client: TestClient,
                                                                  fake_airflow: FakeAirflow) -> None:
    assert client.post("/api/admin/runs/documents").json()["by"] == "airflow"
    assert fake_airflow.runs[0]["dag_run_id"].startswith("console__")
    assert _latest(client)["state"] == "running"  # visible at once, before Airflow's first step reports

    assert client.post("/api/admin/runs/documents/pause", json={"paused": True}).json()["paused"] is True
    assert client.post("/api/admin/runs/documents").json()["by"] == "engine"  # Airflow would leave it queued
    with session_scope() as session:
        session.execute(delete(Job))
    fake_airflow.down = True
    assert client.post("/api/admin/runs/documents").json()["by"] == "engine"
    assert client.get("/api/admin/runs").status_code == 200  # the history does not need Airflow


def test_airflow_failing_before_it_reaches_us_is_noticed(client: TestClient, fake_airflow: FakeAirflow) -> None:
    fake_airflow.runs = [{"dag_run_id": "scheduled__9", "state": "failed"}]
    assert "PDR_SERVICE_TOKEN" in client.get("/api/admin/runs/schedule").json()["problem"]


def test_one_source_down_does_not_stop_the_others_or_empty_the_website(client: TestClient) -> None:
    with session_scope() as session:
        source = session.scalar(select(Source).order_by(Source.id))
        name, root = source.name, source.root
        source.root = root + "-unmounted"
        removed = select(func.count()).where(Document.status == DocStatus.SOURCE_REMOVED)
        before = session.scalar(removed)
    try:
        _work(enqueue_job(JobKind.INGEST))
        run = _latest(client)
        assert run["state"] == "succeeded" and run["label"] == "Collect only"
        assert name in run["steps"][0]["summary"] and run["steps"][0]["attention"]
        with session_scope() as session:
            assert session.scalar(removed) == before  # nothing was taken for deleted
            for other in session.scalars(select(Source)):
                other.root = root + "-unmounted"
        _work(enqueue_job(JobKind.INGEST))
        failed = _latest(client)
        assert failed["state"] == "failed" and failed["problem"]["title"] == "Your sources could not be read"
    finally:
        from propdocs_engine.cli.seed_all import main as seed_all

        seed_all()
