"""Production refuses the demo's settings, keeps the console closed, and lets exactly one person in to set it up."""

import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from propdocs_core.config import SETTINGS, Settings
from propdocs_core.preflight import problems

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from propdocs_api.main import APP

    monkeypatch.setattr(SETTINGS, "ENVIRONMENT", "production")
    return TestClient(APP, follow_redirects=False)


def test_the_demo_configuration_is_refused_and_every_problem_is_named() -> None:
    found = "\n".join(problems(Settings(ENVIRONMENT="production", DEMO_LOGIN=True, OBJECT_STORE="s3",
                                        S3_SECRET_KEY="dev-only-x", SERVICE_TOKEN="dev-only-y",
                                        SCHEDULER="airflow", AIRFLOW_URL="http://airflow:8080",
                                        DATABASE_URL="postgresql+psycopg://propdocs:propdocs@postgres/propdocs")))
    for name in ("SECRET_KEY", "DEMO_LOGIN", "COOKIE_SECURE", "S3_SECRET_KEY", "SERVICE_TOKEN", "POSTGRES_PASSWORD",
                 "AIRFLOW_PASSWORD"):
        assert name in found
    assert problems(Settings(ENVIRONMENT="demo", DEMO_LOGIN=True)) == []


def test_the_generated_environment_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    spec = importlib.util.spec_from_file_location("new_env", ROOT / "scripts" / "new_env.py")
    new_env = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(new_env)
    text = new_env.render((ROOT / ".env.example").read_text("utf-8"), "https://console.example.com/")
    values = dict(line.split("=", 1) for line in text.splitlines() if line and not line.startswith("#"))
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("PDR_DATABASE_URL", f"postgresql+psycopg://propdocs:{values['PDR_POSTGRES_PASSWORD']}@db/x")
    assert problems(Settings(_env_file=None)) == []


def test_an_unconfigured_production_console_is_closed(client: TestClient) -> None:
    assert client.get("/api/admin/documents").status_code == 401
    assert client.get("/api/admin/documents", headers={"X-Actor": "someone"}).status_code == 401
    assert client.post("/api/auth/demo/ADMIN").status_code == 404


def test_the_setup_link_works_once(client: TestClient) -> None:
    from propdocs_api.identity import setup_link
    from propdocs_core.db import session_scope

    with session_scope() as session:
        old = setup_link.create(session).rsplit("/", 1)[1]
        link = setup_link.create(session).rsplit("/", 1)[1]
    assert "error=" in client.get(f"/api/auth/setup/{old}").headers["location"]  # replaced by the newer one
    opened = client.get(f"/api/auth/setup/{link}")
    assert opened.status_code == 303 and "error" not in opened.headers["location"]
    assert client.get("/api/auth/me").json()["user"]["role"] == "ADMIN"
    assert client.get("/api/admin/documents").status_code == 200
    client.cookies.clear()
    assert "error=" in client.get(f"/api/auth/setup/{link}").headers["location"]
    assert client.get("/api/admin/documents").status_code == 401
    assert "error=" in client.get("/api/auth/setup/forged").headers["location"]
