"""End to end: seed -> pipeline -> review -> publish -> revoke, through the HTTP API."""

import json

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


def _demo_doc(client: TestClient, demo_id: int) -> int:
    rows = client.get("/api/admin/documents", params={"status": "NEEDS_REVIEW", "page_size": 200}).json()["items"]
    for row in rows:
        detail = client.get(f"/api/admin/documents/{row['id']}").json()
        if detail["candidates"] and detail["candidates"][0]["property_id"] == demo_id and row["doc_type"] == "BROCHURE":
            return row["id"]
    raise AssertionError("demo brochure not in review queue")


def test_gap_is_filled_after_human_approval_and_revoked_when_source_disappears(client: TestClient) -> None:
    demo_id = json.loads(SETTINGS.DEMO_STATE_PATH.read_text())["DEMO_PROPERTY_ID"]
    assert client.get(f"/api/listings/properties/{demo_id}").json()["documents"] == []

    doc_id = _demo_doc(client, demo_id)
    assert client.get(f"/api/listings/documents/{doc_id}/file").status_code == 404
    detail = client.post(f"/api/admin/documents/{doc_id}/assign", json={"actor": "tester"}).json()
    assert detail["assignment"]["is_published"] and detail["assignment"]["is_human_verified"]
    assert [d["id"] for d in client.get(f"/api/listings/properties/{demo_id}").json()["documents"]] == [doc_id]
    served = client.get(f"/api/listings/documents/{doc_id}/file")
    assert served.status_code == 200 and served.content.startswith(b"%PDF")
    assert served.headers["x-served-from"] == "local"  # bytes come from the object store, not the share

    metrics = client.get("/api/admin/metrics").json()
    assert metrics["published_without_approval"] == 0 and metrics["aliases_learned"] >= 1

    source = next(s for s in client.get("/api/admin/sources").json() if "Marketing" in s["name"])
    rel_path = detail["rel_path"]
    path = SETTINGS.SHARED_DRIVES_ROOT / "Google Drive - Marketing" / rel_path
    assert source and path.exists()
    path.unlink()
    from propdocs_core.db import session_scope
    from propdocs_engine.pipeline.ingest import sync_sources

    with session_scope() as session:
        sync_sources(session)
    assert client.get(f"/api/listings/properties/{demo_id}").json()["documents"] == []
    assert client.get(f"/api/admin/documents/{doc_id}").json()["document"]["status"] == "SOURCE_REMOVED"


def test_internal_doc_types_never_publish(client: TestClient) -> None:
    rows = client.get("/api/admin/documents", params={"status": "AUTO_ACCEPTED", "doc_type": "LEASE"}).json()["items"]
    assert rows
    detail = client.get(f"/api/admin/documents/{rows[0]['id']}").json()
    assert detail["assignment"]["is_published"] is False


def test_corrupt_file_is_error_and_cannot_be_mapped(client: TestClient) -> None:
    rows = client.get("/api/admin/documents", params={"status": "ERROR"}).json()["items"]
    assert len(rows) >= 10  # truncated uploads + error pages saved as .pdf
    assert all(r["error_code"].startswith("PDF_UNREADABLE") for r in rows)
    response = client.post(f"/api/admin/documents/{rows[0]['id']}/assign", json={"property_id": 1})
    assert response.status_code == 409


def test_scans_without_text_never_auto_accept(client: TestClient) -> None:
    rows = client.get("/api/admin/documents", params={"q": "2023 scans", "page_size": 200}).json()["items"]
    scans = [r for r in rows if r["error_code"] == "NO_TEXT_LAYER"]
    assert scans and all(r["status"] != "AUTO_ACCEPTED" for r in scans)


def test_second_pass_clears_verified_duplicates(client: TestClient) -> None:
    from propdocs_core.db import session_scope
    from propdocs_engine.pipeline.resolve import resolve_pending

    rows = client.get("/api/admin/documents", params={"q": "Downloads copy", "page_size": 200}).json()["items"]
    copy = next(r for r in rows if r["status"] == "NEEDS_REVIEW")
    original = next(
        r for r in client.get("/api/admin/documents", params={"q": copy["file_name"], "page_size": 50}).json()["items"]
        if r["id"] != copy["id"]
    )
    client.post(f"/api/admin/documents/{original['id']}/assign", json={"actor": "tester"})
    with session_scope() as session:
        outcome = resolve_pending(session, open_queue=True)
    assert outcome["cleared_from_queue"] >= 1
    detail = client.get(f"/api/admin/documents/{copy['id']}").json()
    assert detail["document"]["status"] == "AUTO_ACCEPTED"
    assert detail["candidates"][0]["reason"].startswith("DUPLICATE_OF_VERIFIED")


def test_pagination_caps_page_size(client: TestClient) -> None:
    assert client.get("/api/admin/documents", params={"page_size": 10_000}).status_code == 422
    page = client.get("/api/admin/documents", params={"page_size": 50, "page": 2}).json()
    assert page["page"] == 2 and len(page["items"]) == 50
