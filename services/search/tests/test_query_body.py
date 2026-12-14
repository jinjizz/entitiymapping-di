"""The search service's query translation, tested without a cluster."""

from propdocs_core.search.contract import ListingQuery, ListingSort
from propdocs_search.index import _body


def test_free_text_is_fuzzy_and_filters_are_applied() -> None:
    body = _body(ListingQuery(q="seatle", has_docs=True, city="Seattle", min_sqft=2000, offset=24, limit=12))
    match = body["query"]["bool"]["must"][0]["multi_match"]
    assert match["query"] == "seatle" and match["fuzziness"] == "AUTO"
    filters = body["query"]["bool"]["filter"]
    assert {"term": {"city.raw": "Seattle"}} in filters
    assert {"range": {"published_docs": {"gt": 0}}} in filters
    assert body["from"] == 24 and body["size"] == 12


def test_payload_round_trip() -> None:
    query = ListingQuery(q="x", sort=ListingSort.SIZE_DESC, limit=5)
    assert ListingQuery.from_payload(query.to_payload()) == query
