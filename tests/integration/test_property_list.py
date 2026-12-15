"""The console's property list: state chips, city and document-type filters, sorting and facet counts agree."""

import pytest
from fastapi.testclient import TestClient

URL = "/api/admin/properties/coverage"


@pytest.fixture(scope="module")
def client() -> TestClient:
    from propdocs_api.main import APP
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    run_pipeline()
    return TestClient(APP)


def _all(client: TestClient, **params) -> dict:  # noqa: ANN003
    response = client.get(URL, params={"page_size": 200, **params})
    assert response.status_code == 200, response.text
    return response.json()


def test_state_chips_match_their_rows(client: TestClient) -> None:
    states = _all(client)["facets"]["states"]
    assert states["all"] == 200
    for state in ("gaps", "waiting", "complete", "hidden"):
        body = _all(client, state=state)
        assert body["total"] == states[state]
    assert all(r["published_documents"] == 0 for r in _all(client, state="gaps")["items"])
    assert all(r["pending_review"] > 0 for r in _all(client, state="waiting")["items"])
    assert states["gaps"] + states["complete"] == states["all"] - states["hidden"]


def test_city_and_type_filters(client: TestClient) -> None:
    cities = _all(client)["facets"]["cities"]
    city = cities[0]["city"]
    in_city = _all(client, city=city)
    assert in_city["total"] == cities[0]["count"] and all(r["property"]["city"] == city for r in in_city["items"])

    has = _all(client, doc_type="BROCHURE")
    lacks = _all(client, doc_type="BROCHURE", missing_type=True)
    assert has["total"] > 0 and has["total"] + lacks["total"] == 200
    assert all("BROCHURE" in r["doc_types"] for r in has["items"])
    assert all("BROCHURE" not in r["doc_types"] for r in lacks["items"])


def test_sorting_and_unknown_values(client: TestClient) -> None:
    sizes = [r["property"]["building_sqft"] for r in _all(client, sort="size")["items"]]
    assert sizes == sorted(sizes, reverse=True)
    assert client.get(URL, params={"sort": "nope"}).status_code == 422
    assert _all(client, gaps_only=True)["total"] == _all(client, state="gaps")["total"]
