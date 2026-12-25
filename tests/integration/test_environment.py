"""Settings, Configuration: what used to be a file on the server, changed from the console, safely."""

import importlib.util
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, update

from propdocs_core import environment, runtime, storage
from propdocs_core.config import SETTINGS
from propdocs_core.db import session_scope
from propdocs_core.models import AppSetting, IdentityProvider, User

ROOT = Path(__file__).resolve().parents[2]
TOKEN = "test-service-token"
URL = "/api/admin/environment"


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    from propdocs_api.main import APP

    monkeypatch.setattr(SETTINGS, "SERVICE_TOKEN", TOKEN)
    yield TestClient(APP)
    with session_scope() as session:
        session.execute(delete(AppSetting).where(AppSetting.key.in_((environment.STORE_KEY, "REQUIRE_SIGN_IN"))))
        session.commit()
        runtime.apply(session, force=True)


def _airflow(monkeypatch: pytest.MonkeyPatch, answers: bool = True) -> None:
    def get(url: str, **_kwargs: object) -> httpx.Response:
        if not answers:
            raise httpx.ConnectError("refused")
        return httpx.Response(200, json={"scheduler": {"status": "healthy"}}, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)


def _variable(body: dict, key: str) -> dict:
    return next(v for g in body["groups"] for v in g["variables"] if v["key"] == key)


def _save(client: TestClient, group: str, **values: object) -> httpx.Response:
    return client.put(f"{URL}/{group}", json={"values": values})


def test_a_change_applies_at_once_and_can_be_taken_back(client: TestClient) -> None:
    installed = SETTINGS.ORGANISATION
    body = _save(client, "general", ORGANISATION="Mumbai Warehousing").json()
    assert body["saved"] and _variable(body, "ORGANISATION")["changed_here"]
    assert client.get("/api/auth/me").json()["organisation"] == "Mumbai Warehousing"
    assert client.get("/api/auth/providers").json()["organisation"] == "Mumbai Warehousing"
    _save(client, "general", ORGANISATION=None)
    assert client.get("/api/auth/me").json()["organisation"] == installed


def test_a_password_is_stored_encrypted_and_never_shown_or_logged(client: TestClient,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    _airflow(monkeypatch)
    secret = "correct-horse-battery"
    response = _save(client, "schedule", SCHEDULER="airflow", AIRFLOW_URL="http://airflow:8080",
                     AIRFLOW_PASSWORD=secret, SYNC_INTERVAL_SECONDS="3600", LEARNING_SCHEDULE="off")
    assert response.json()["saved"], response.text
    for text in (response.text, client.get(URL).text, client.get("/api/admin/platform/events").text):
        assert secret not in text
    with session_scope() as session:
        assert secret not in str(session.get(AppSetting, environment.STORE_KEY).value)
    # Airflow fetches it, with the schedules, using the token between services. Nobody else can.
    assert client.get("/internal/airflow").status_code == 401
    told = client.get("/internal/airflow", headers={"Authorization": f"Bearer {TOKEN}"}).json()
    assert told == {"user": "admin", "password": secret, "open": False, "pipeline_minutes": 60, "learning": "off"}


def test_nothing_is_saved_when_the_test_fails_unless_told_to(client: TestClient,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    _airflow(monkeypatch, answers=False)
    values = {"SCHEDULER": "airflow", "AIRFLOW_URL": "http://typo:8080"}
    refused = client.put(f"{URL}/schedule", json={"values": values}).json()
    assert refused["saved"] is False and "typo" in refused["test"]["checks"][0]["message"]
    assert _variable(client.get(URL).json(), "AIRFLOW_URL")["value"] != "http://typo:8080"
    assert client.put(f"{URL}/schedule", json={"values": values, "force": True}).json()["saved"] is True


def test_a_stored_secret_is_not_sent_to_a_new_address(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    sent = []

    def get(url: str, headers: dict | None = None, **_kwargs: object) -> httpx.Response:
        sent.append((url, headers))
        return httpx.Response(200, json={}, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)
    assert _save(client, "catalogue", DATAHUB_GMS_URL="http://datahub:8080", DATAHUB_TOKEN="team-token").json()["saved"]
    sent.clear()
    for method, path in (("PUT", f"{URL}/catalogue"), ("POST", f"{URL}/catalogue/test")):
        moved = client.request(method, path, json={"values": {"DATAHUB_GMS_URL": "http://elsewhere:8080"}})
        assert moved.status_code == 422 and "again" in moved.json()["detail"]
    assert sent == []


@pytest.mark.parametrize(("group", "values", "word"), [
    ("general", {"WEBSITE_PUBLIC_URL": "javascript:alert(1)"}, "full address"),
    ("general", {"ORGANISATION": ""}, "fill this in"),
    ("general", {"SECRET_KEY": "x"}, "does not belong"),
    ("schedule", {"AIRFLOW_PASSWORD": "short"}, "12 characters"),
    ("schedule", {"SYNC_INTERVAL_SECONDS": "7"}, "one of the options"),
    ("storage", {"S3_ENDPOINT": "https://s3.amazonaws.com"}, "host and port"),
    ("scans", {"OCR_LANGUAGES": "eng; rm -rf /"}, "language"),
])
def test_bad_values_are_refused_in_words(client: TestClient, group: str, values: dict, word: str) -> None:
    response = client.put(f"{URL}/{group}", json={"values": values})
    assert response.status_code == 422 and word in response.json()["detail"]


def test_demo_accounts_are_only_switched_off_when_someone_can_still_sign_in(client: TestClient,
                                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "DEMO_LOGIN", True)
    with session_scope() as session:  # what other tests connected
        session.execute(update(IdentityProvider).values(enabled=False))
    client.post("/api/auth/demo/admin")
    refused = _save(client, "demo", DEMO_LOGIN="false")
    assert refused.status_code == 409 and "Nobody could sign in" in refused.json()["detail"]
    with session_scope() as session:
        row = session.get(IdentityProvider, "ENTRA") or IdentityProvider(provider="ENTRA", config={},
                                                                         secret_encrypted="")
        was, row.enabled = bool(row.enabled), True
        session.add(row)
        session.add(User(email="real@example.com", provider="ENTRA", subject="env-test", role="ADMIN", active=True))
    try:
        assert _save(client, "demo", DEMO_LOGIN="false").json()["saved"]
        assert client.post("/api/auth/demo/admin").status_code == 404
        assert TestClient(client.app).get(URL).status_code in (401, 403)  # closed, not open to everyone
    finally:
        with session_scope() as session:
            session.get(IdentityProvider, "ENTRA").enabled = was
            session.execute(delete(User).where(User.subject == "env-test"))


def test_production_makes_up_an_airflow_password_once(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    del client
    monkeypatch.setattr(SETTINGS, "ENVIRONMENT", "production")
    monkeypatch.setattr(SETTINGS, "SCHEDULER", "airflow")
    monkeypatch.setattr(SETTINGS, "AIRFLOW_URL", "http://airflow:8080")
    with session_scope() as session:
        assert environment.ensure_airflow_password(session) is True
        assert len(SETTINGS.AIRFLOW_PASSWORD) >= 24
        assert environment.ensure_airflow_password(session) is False


def test_files_move_to_the_new_storage_on_the_next_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    run_pipeline()
    monkeypatch.setattr(SETTINGS, "OBJECT_STORE_DIR", tmp_path / "new")  # as if another store had been chosen
    assert storage.get_object_store().root == tmp_path / "new"  # no restart
    run_pipeline()
    assert len(list((tmp_path / "new").rglob("*.pdf"))) > 200


def test_the_website_learns_which_console_may_frame_it(client: TestClient) -> None:
    _save(client, "general", ADMIN_PUBLIC_URL="https://console.example.com/")
    response = client.get("/api/listings/site/console")
    assert response.json() == {"origin": "https://console.example.com"}
    assert response.headers["x-console-origin"] == "https://console.example.com"
    assert response.headers["x-website-origin"] == "http://localhost:8080"


def test_console_schedules_become_cron(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = ROOT / "services" / "orchestrator" / "dags" / "propdocs_schedules.py"
    spec = importlib.util.spec_from_file_location("propdocs_schedules", path)
    schedules = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(schedules)
    assert [schedules.every(m) for m in (0, 5, 7, 15, 30, 45, 60, 360, 1440)] == [
        None, "*/5 * * * *", "*/10 * * * *", "*/15 * * * *", "*/30 * * * *", "0 * * * *", "0 * * * *",
        "0 */6 * * *", "0 0 * * *"]
    chosen = tmp_path / "schedule.json"
    monkeypatch.setenv("PROPDOCS_SCHEDULE_FILE", str(chosen))
    assert schedules.pipeline_schedule() == "*/15 * * * *"  # an Airflow of your own has no file
    chosen.write_text('{"pipeline_minutes": 60, "learning": "off"}')
    assert schedules.pipeline_schedule() == "0 * * * *" and schedules.learning_schedule() is None
