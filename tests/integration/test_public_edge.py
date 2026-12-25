"""The public website under load and on bad connections: caching that never shows an old document, limits, repeats."""

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from propdocs_core import cache
from propdocs_core.config import SETTINGS
from propdocs_core.db import SESSION_FACTORY, session_scope
from propdocs_core.models import Assignment, Enquiry, Property, Source
from propdocs_core.search.contract import ListingSort

CACHE_URL = os.environ.get("PDR_TEST_CACHE_URL", "")
WITH_CACHE = pytest.mark.skipif(not CACHE_URL, reason="needs a Valkey or Redis at PDR_TEST_CACHE_URL")


@pytest.fixture(scope="module")
def client() -> TestClient:
    from propdocs_api.main import APP
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    run_pipeline()
    return TestClient(APP)


@pytest.fixture
def shared_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "CACHE_URL", CACHE_URL)
    monkeypatch.setattr(cache, "PREFIX", f"test-{uuid.uuid4().hex[:8]}")


def _published() -> tuple[int, int]:
    with SESSION_FACTORY() as session:
        return session.execute(select(Assignment.document_id, Assignment.property_id)
                               .where(Assignment.is_published.is_(True)).limit(1)).one()


@WITH_CACHE
@pytest.mark.usefixtures("shared_cache")
def test_a_discarded_document_leaves_the_cache_at_once(client: TestClient) -> None:
    document, prop = _published()
    page = f"/api/listings/properties/{prop}"
    assert [client.get(page).headers["X-Cache"] for _ in range(2)] == ["MISS", "HIT"]
    client.post(f"/api/admin/documents/{document}/discard", json={"reason": "test"})
    after = client.get(page)
    assert after.headers["X-Cache"] == "MISS"
    assert document not in [d["id"] for d in after.json()["documents"]]


@WITH_CACHE
@pytest.mark.usefixtures("shared_cache")
def test_a_changed_property_and_page_leave_the_cache_too(client: TestClient) -> None:
    move = lambda: client.patch("/api/admin/properties/1", json={"city": "Kent"})  # noqa: E731
    publish = lambda: client.post("/api/admin/site/home/publish")  # noqa: E731
    for url, change in (("/api/listings/facets", move), ("/api/listings/site", publish)):
        client.get(url)
        assert client.get(url).headers["X-Cache"] == "HIT"
        assert change().status_code == 200
        assert client.get(url).headers["X-Cache"] == "MISS", url


def test_the_website_works_without_the_cache_server(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "CACHE_URL", "redis://127.0.0.1:1/0")
    try:
        assert client.get("/api/listings/facets").status_code == 200
        ready = client.get("/api/health/ready")
        assert ready.status_code == 200 and ready.json()["cache"] is False
    finally:
        cache.BREAKER.__init__()


def test_an_unchanged_answer_is_not_sent_twice(client: TestClient) -> None:
    first = client.get("/api/listings/properties")
    again = client.get("/api/listings/properties", headers={"If-None-Match": first.headers["ETag"]})
    assert again.status_code == 304 and not again.content
    other = client.get("/api/listings/properties?page=2", headers={"If-None-Match": first.headers["ETag"]})
    assert other.status_code == 200


def test_a_file_in_a_browsers_cache_stops_working_when_it_is_taken_down(client: TestClient) -> None:
    document, _ = _published()
    url = f"/api/listings/documents/{document}/file"
    held = {"If-None-Match": client.get(url).headers["ETag"]}
    assert client.get(url, headers=held).status_code == 304
    client.post(f"/api/admin/documents/{document}/discard", json={"reason": "test"})
    assert client.get(url, headers=held).status_code == 404


def test_file_names_cannot_write_headers() -> None:
    from propdocs_api.services.files import disposition

    assert disposition('a"; evil="x.pdf').startswith('inline; filename="a_; evil=_x.pdf"')
    marathi = disposition("भाडेकरार.pdf")
    assert marathi.isascii() and "filename*=UTF-8''%E0%A4%AD" in marathi
    assert "\n" not in disposition("a\r\nSet-Cookie: x=1.pdf")


def test_one_visitor_cannot_take_everything(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "PUBLIC_REQUESTS_PER_MINUTE", 3)
    greedy = {"X-Forwarded-For": f"spoofed, {uuid.uuid4().hex[:12]}"}
    codes = [client.get("/api/listings/facets", headers=greedy).status_code for _ in range(9)]
    assert codes[:3] == [200] * 3 and 429 in codes  # a new minute may begin in between
    another = {"X-Forwarded-For": f"spoofed, {uuid.uuid4().hex[:12]}"}
    assert client.get("/api/listings/facets", headers=another).status_code == 200


def test_the_visitors_address_is_the_one_our_own_proxies_saw(monkeypatch: pytest.MonkeyPatch) -> None:
    from starlette.requests import Request

    from propdocs_api.identity.client import client_address

    request = Request({"type": "http", "client": ("10.0.0.9", 1),
                       "headers": [(b"x-forwarded-for", b"6.6.6.6, 203.0.113.7, 10.0.0.1")]})
    monkeypatch.setattr(SETTINGS, "TRUSTED_PROXY_HOPS", 2)
    assert client_address(request) == "203.0.113.7"
    monkeypatch.setattr(SETTINGS, "TRUSTED_PROXY_HOPS", 1)
    assert client_address(request) == "10.0.0.1"


# ---- repeats -------------------------------------------------------------------------------------------------


def _count(model) -> int:  # noqa: ANN001
    with session_scope() as session:
        return session.scalar(select(func.count()).select_from(model)) or 0


def test_a_repeated_request_does_the_work_once(client: TestClient) -> None:
    enquiry = {"name": "Ann", "email": "ann@example.com", "message": "Is this space free in May?"}
    building = {"street_number": "77", "street_name": "Repeat Road", "city": "Kent", "state": "WA", "zipcode": "98032",
                "building_sqft": 1000, "year_built": 1990}
    source = {"name": f"Twice {uuid.uuid4().hex[:6]}", "kind": "SHAREPOINT", "secret": "s", "config": {}}
    for url, body, model in (("/api/listings/enquiries", enquiry, Enquiry), ("/api/admin/properties", building,
                                                                            Property),
                             ("/api/admin/connections", source, Source)):
        before, key = _count(model), {"Idempotency-Key": uuid.uuid4().hex}
        first = client.post(url, json=body, headers=key)
        assert first.is_success, first.text
        again = client.post(url, json=body, headers=key)
        assert again.json() == first.json() and again.headers["Idempotent-Replayed"] == "true"
        assert _count(model) == before + 1
        changed = client.post(url, json={**body, "name": "Bob", "street_name": "Other Road"}, headers=key)
        assert changed.status_code == 422 and _count(model) == before + 1


def test_a_failed_request_does_not_use_up_its_key(client: TestClient) -> None:
    key = {"Idempotency-Key": uuid.uuid4().hex}
    taken = {"name": f"Free {uuid.uuid4().hex[:6]}", "kind": "NOPE", "config": {}}
    assert client.post("/api/admin/connections", json=taken, headers=key).status_code == 422
    right = client.post("/api/admin/connections", json={**taken, "kind": "SHAREPOINT"}, headers=key)
    assert right.status_code == 200


# ---- for operators -------------------------------------------------------------------------------------------


def test_metrics_and_health(client: TestClient) -> None:
    client.get("/api/listings/properties/1")
    page = client.get("/metrics").text
    assert "propdocs_published_without_approval 0.0" in page and "propdocs_database_up 1.0" in page
    assert 'route="/api/listings/properties/{property_id}"' in page  # the route, never the id
    assert client.get("/api/health/live").json() == {"status": "ok"}
    assert client.get("/api/health/ready").json()["database"] is True


def test_a_request_id_comes_back_and_a_strange_one_is_replaced(client: TestClient) -> None:
    ask = lambda value: client.get("/api/health", headers={"X-Request-ID": value}).headers["X-Request-ID"]  # noqa: E731
    assert ask("trace-12345678") == "trace-12345678"
    assert ask("bad id\"") != "bad id\""


@pytest.mark.parametrize("sort", [s.value for s in ListingSort])
@pytest.mark.parametrize("has_docs", ["true", "false"])
def test_every_way_to_browse_works_with_the_websites_rights(client: TestClient, sort: str, has_docs: str) -> None:
    answer = client.get("/api/listings/properties", params={"sort": sort, "has_docs": has_docs, "page_size": 100})
    assert answer.status_code == 200, answer.text
    counts = [item["published_documents"] for item in answer.json()["items"]]
    assert counts and all((n > 0) == (has_docs == "true") for n in counts)
    if sort == ListingSort.DOCS_DESC.value:
        assert counts == sorted(counts, reverse=True)
