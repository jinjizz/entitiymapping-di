"""Role-based access (demo sign-in per role, area guards, sign-out) and website enquiries."""

import pytest
from fastapi.testclient import TestClient

from propdocs_core.config import SETTINGS


@pytest.fixture(scope="module")
def app():  # noqa: ANN201
    from propdocs_api.main import APP
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    return APP


@pytest.fixture
def demo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "DEMO_LOGIN", True)


def _as(app, role: str) -> TestClient:  # noqa: ANN001
    client = TestClient(app, follow_redirects=False)
    response = client.post(f"/api/auth/demo/{role}")
    assert response.status_code == 200, response.text
    return client


def test_demo_sign_in_is_off_by_default(app) -> None:  # noqa: ANN001
    client = TestClient(app)
    assert client.post("/api/auth/demo/document_manager").status_code == 404
    assert client.get("/api/auth/providers").json()["demo_roles"] == []


def test_demo_roles_are_offered_and_console_needs_a_session(app, demo) -> None:  # noqa: ANN001, ARG001
    anonymous = TestClient(app)
    roles = [r["role"] for r in anonymous.get("/api/auth/providers").json()["demo_roles"]]
    assert roles == ["ADMIN", "DOCUMENT_MANAGER", "WEBSITE_EDITOR"]
    assert anonymous.get("/api/admin/metrics").status_code == 401
    assert anonymous.post("/api/auth/demo/nobody").status_code == 404
    assert anonymous.post("/api/auth/demo/reviewer").status_code == 404  # retired role


def test_each_role_sees_only_its_areas(app, demo) -> None:  # noqa: ANN001, ARG001
    docs = _as(app, "document_manager")
    me = docs.get("/api/auth/me").json()
    assert me["user"]["role"] == "DOCUMENT_MANAGER" and me["user"]["role_label"] == "Documents team"
    assert me["permissions"]["documents"] == {"read": True, "write": True}
    assert me["permissions"]["website"] == {"read": False, "write": False}
    assert docs.get("/api/admin/connections").status_code == 200
    assert docs.get("/api/admin/site").status_code == 403
    assert docs.get("/api/admin/enquiries").status_code == 403
    assert docs.get("/api/admin/platform/users").status_code == 403

    site = _as(app, "website_editor")
    assert site.get("/api/admin/site").status_code == 200
    assert site.get("/api/admin/enquiries").status_code == 200
    assert site.get("/api/admin/documents").status_code == 200  # to find documents to attach
    assert site.get("/api/admin/connections").status_code == 403
    assert site.get("/api/admin/matching/settings").status_code == 403
    assert site.post("/api/admin/jobs/QUALITY").status_code == 403

    admin = _as(app, "admin")
    assert admin.get("/api/admin/platform/users").status_code == 200
    assert admin.get("/api/admin/site").status_code == 200


def test_activity_log_and_system_status_are_for_administrators_only(app, demo) -> None:  # noqa: ANN001, ARG001
    for role in ("document_manager", "website_editor"):
        client = _as(app, role)
        assert client.get("/api/admin/audit").status_code == 403
        assert client.get("/api/admin/system").status_code == 403
        assert client.get("/api/admin/metrics").status_code == 200  # counts on their own pages still work
    admin = _as(app, "admin")
    assert admin.get("/api/admin/audit").status_code == 200
    assert admin.get("/api/admin/system").status_code == 200


def test_sign_out_ends_the_session_and_is_recorded(app, demo) -> None:  # noqa: ANN001, ARG001
    docs = _as(app, "document_manager")
    response = docs.post("/api/auth/logout")
    assert response.status_code == 303 and response.headers["location"].endswith("/signin?signed_out=1")
    assert docs.get("/api/auth/me").json()["signed_in"] is False
    events = _as(app, "admin").get("/api/admin/platform/events", params={"action": "SIGN_OUT"}).json()
    assert events["total"] >= 1 and events["items"][0]["action"] == "SIGN_OUT"


def test_enquiry_reaches_the_inbox_and_moves_along(app) -> None:  # noqa: ANN001
    public = TestClient(app)
    form = {"name": "Sam Tenant", "email": "Sam@Example.com", "topic": "TOUR", "property_code": "nope",
            "message": "We need 20,000 SF near the port by spring."}
    assert public.post("/api/listings/enquiries", json={**form, "email": "not-an-email"}).status_code == 422
    assert public.post("/api/listings/enquiries", json={**form, "website": "bot"}).status_code == 201
    assert public.post("/api/listings/enquiries", json=form).status_code == 201

    inbox = public.get("/api/admin/enquiries").json()  # open demo mode: no session needed
    mine = [e for e in inbox["items"] if e["name"] == "Sam Tenant"]
    assert len(mine) == 1, "the honeypot submission must be dropped"
    assert mine[0]["email"] == "sam@example.com" and mine[0]["property_code"] is None
    assert inbox["counts"]["NEW"] >= 1
    updated = public.patch(f"/api/admin/enquiries/{mine[0]['id']}", json={"status": "CONTACTED", "note": "Called"})
    assert updated.json()["status"] == "CONTACTED"


def test_site_library_and_new_pages(app) -> None:  # noqa: ANN001
    client = TestClient(app)
    library = client.get("/api/admin/site/library").json()
    assert any(p["src"] == "/images/hero.jpg" for p in library["photos"])
    pages = {p["id"]: p for p in client.get("/api/admin/site").json()}
    assert {"home", "about", "contact", "property", "company"} <= set(pages)
    about = pages["about"]["draft"]
    bad_photo = {**about, "hero": {**about["hero"], "image": "https://elsewhere.example/x.jpg"}}
    assert client.put("/api/admin/site/about/draft", json=bad_photo).status_code == 422
    bad_link = {**about, "story": {**about["story"], "body": "See [this](javascript:alert(1))"}}
    assert client.put("/api/admin/site/about/draft", json=bad_link).status_code == 422
    fewer = {**about, "values": {**about["values"], "items": about["values"]["items"][:2]}}
    assert client.put("/api/admin/site/about/draft", json=fewer).status_code == 200
    public = client.get("/api/listings/site").json()
    assert public["company"]["announcement"]["text"] == ""
