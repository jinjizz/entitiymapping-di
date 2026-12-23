"""The random double-check of automatic filings, and documents that belong to several properties."""

import pytest
from fastapi.testclient import TestClient

from propdocs_core.config import SETTINGS


@pytest.fixture(scope="module")
def client():
    from propdocs_api.main import APP
    from propdocs_core import runtime
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(SETTINGS, "SPOT_CHECK_RATE", 0.4)
        patch.setattr(runtime, "apply", lambda *_args, **_kwargs: None)  # a run re-reads the stored settings
        run_pipeline()
    yield TestClient(APP)
    seed_all()
    run_pipeline()


def _waiting(client: TestClient) -> list[dict]:
    return client.get("/api/admin/documents", params={"spot_check": True, "page_size": 200}).json()["items"]


def _accuracy(client: TestClient) -> dict:
    return client.get("/api/admin/matching/accuracy").json()


def test_a_share_of_automatic_filings_waits_for_a_second_look(client: TestClient) -> None:
    filed = client.get("/api/admin/documents", params={"status": "AUTO_ACCEPTED"}).json()["total"]
    waiting = _waiting(client)
    assert 0.2 * filed < len(waiting) < 0.6 * filed
    assert all(row["status"] == "AUTO_ACCEPTED" for row in waiting)
    summary = _accuracy(client)
    assert summary["waiting"] == len(waiting) and summary["checked"] == 0 and summary["accuracy"] is None


def test_confirming_and_correcting_measure_the_matcher(client: TestClient) -> None:
    right, wrong, junk = _waiting(client)[:3]
    detail = client.get(f"/api/admin/documents/{right['id']}").json()
    assert detail["is_spot_check"] is True
    client.post(f"/api/admin/documents/{right['id']}/assign", json={"property_id": detail["assignment"]["property_id"]})
    other = client.get(f"/api/admin/documents/{wrong['id']}").json()["assignment"]["property_id"] % 200 + 1
    client.post(f"/api/admin/documents/{wrong['id']}/assign", json={"property_id": other})
    client.post(f"/api/admin/documents/{junk['id']}/discard", json={"reason": "Not a property document"})
    summary = _accuracy(client)
    assert (summary["checked"], summary["right"]) == (3, 1)
    assert summary["accuracy_at_least"] < summary["accuracy"]
    assert summary["by_matcher"][0]["version"] == "rules-v2"
    assert right["id"] not in {row["id"] for row in _waiting(client)}


def test_one_document_can_cover_several_properties(client: TestClient) -> None:
    doc_id = client.get("/api/admin/documents", params={"status": "AUTO_ACCEPTED", "doc_type": "BROCHURE"}).json()[
        "items"][0]["id"]
    first = client.get(f"/api/admin/documents/{doc_id}").json()["filed_under"][0]["property_id"]
    second, third = first % 200 + 1, (first + 1) % 200 + 1
    url = f"/api/admin/documents/{doc_id}/properties"
    assert client.post(f"{url}/{second}").status_code == 200
    detail = client.post(f"{url}/{third}").json()
    assert [f["property_id"] for f in detail["filed_under"]] == [first, second, third]
    assert detail["document"]["status"] == "APPROVED"
    for property_id in (first, second, third):  # a brochure for three buildings is on all three pages, served once
        shown = client.get(f"/api/listings/properties/{property_id}").json()["documents"]
        assert doc_id in [d["id"] for d in shown]
    assert client.get(f"/api/listings/documents/{doc_id}/file").status_code == 200

    assert client.post(f"{url}/{second}").status_code == 409  # already there
    assert len(client.delete(f"{url}/{second}").json()["filed_under"]) == 2
    assert client.delete(f"{url}/{third}").status_code == 200
    assert client.delete(f"{url}/{first}").status_code == 409  # the last one: discard instead
    actions = [a["action"] for a in client.get(f"/api/admin/documents/{doc_id}").json()["audit"]]
    assert actions.count("HUMAN_ADD") == 2 and actions.count("HUMAN_REMOVE") == 2


def test_people_may_share_a_document_between_properties_but_machines_may_not(client: TestClient) -> None:
    from propdocs_core.db import session_scope
    from propdocs_core.models import Assignment
    from propdocs_engine.pipeline.quality import single_owner

    doc_id = client.get("/api/admin/documents", params={"status": "AUTO_ACCEPTED"}).json()["items"][0]["id"]
    first = client.get(f"/api/admin/documents/{doc_id}").json()["filed_under"][0]["property_id"]
    with session_scope() as session:
        assert single_owner(session)["passed"]
        session.add(Assignment(document_id=doc_id, property_id=first % 200 + 1, method="AUTO"))
        session.flush()
        assert not single_owner(session)["passed"]
        session.rollback()
