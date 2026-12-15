"""Properties in the console: the website team adds and edits them and attaches documents; old roles migrate."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from propdocs_core.config import SETTINGS
from propdocs_core.constants import PUBLIC_DOC_TYPES, DocStatus

NEW = {"street_number": "1200", "street_name": "Harbor Way S", "city": "Kent", "zipcode": "98032",
       "building_sqft": 84000, "year_built": 2019}


@pytest.fixture(scope="module")
def app():  # noqa: ANN201
    from propdocs_api.main import APP
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    run_pipeline()
    return APP


@pytest.fixture
def site(app, monkeypatch: pytest.MonkeyPatch) -> TestClient:  # noqa: ANN001
    monkeypatch.setattr(SETTINGS, "DEMO_LOGIN", True)
    client = TestClient(app)
    assert client.post("/api/auth/demo/website_editor").status_code == 200
    return client


def test_website_team_adds_and_edits_a_property(site: TestClient) -> None:
    created = site.post("/api/admin/properties", json=NEW)
    assert created.status_code == 201, created.text
    prop = created.json()
    assert prop["property_code"].startswith("98032-") and prop["is_listed"] is True
    assert prop["lat"] != 0  # placed at the ZIP code's centre when no location is given

    again = site.post("/api/admin/properties", json={**NEW, "property_code": prop["property_code"]})
    assert again.status_code == 409

    change = {"street_name": "Harbour Way S", "is_listed": False}
    edited = site.patch(f"/api/admin/properties/{prop['id']}", json=change)
    assert edited.status_code == 200 and edited.json()["street_name"] == "Harbour Way S"
    assert TestClient(site.app).get(f"/api/listings/properties/{prop['id']}").status_code == 404  # off the website

    assert site.post("/api/admin/properties", json={**NEW, "zipcode": "abc"}).status_code == 422


def test_attaching_a_document_is_a_human_approval_and_publishes_only_public_types(site: TestClient) -> None:
    from propdocs_core.db import session_scope
    from propdocs_core.models import Document

    with session_scope() as session:
        waiting = session.scalars(select(Document).where(Document.status == DocStatus.NEEDS_REVIEW)).all()
        public = next(d.id for d in waiting if d.doc_type in PUBLIC_DOC_TYPES)
        private = next(d.id for d in waiting if d.doc_type not in PUBLIC_DOC_TYPES)
    target = site.post("/api/admin/properties", json={**NEW, "street_number": "77"}).json()["id"]

    for doc_id in (public, private):
        response = site.post(f"/api/admin/documents/{doc_id}/assign", json={"property_id": target})
        assert response.status_code == 200 and response.json()["document"]["status"] == DocStatus.APPROVED

    attached = {d["id"]: d for d in site.get(f"/api/admin/properties/{target}/documents").json()}
    assert attached[public]["is_published"] is True and attached[public]["human_verified"] is True
    assert attached[private]["is_published"] is False  # approval never overrides the public-type rule


def test_retired_roles_move_to_the_new_ones() -> None:
    from propdocs_core.db import retire_old_roles, session_scope
    from propdocs_core.models import User

    with session_scope() as session:
        session.add_all([User(email="old.reviewer@x.example", provider="DEMO", subject="r", role="REVIEWER"),
                         User(email="old.viewer@x.example", provider="DEMO", subject="v", role="VIEWER")])
    assert retire_old_roles() == 2
    with session_scope() as session:
        users = {u.email: u for u in session.scalars(select(User).where(User.email.like("old.%")))}
        assert users["old.reviewer@x.example"].role == "DOCUMENT_MANAGER" and users["old.reviewer@x.example"].active
        assert users["old.viewer@x.example"].role == "DOCUMENT_MANAGER" and not users["old.viewer@x.example"].active
    assert retire_old_roles() == 0
