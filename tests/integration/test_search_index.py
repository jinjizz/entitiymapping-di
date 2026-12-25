"""The search index against a real OpenSearch: rebuilt without a gap, updated one property at a time."""

import os
import threading

import pytest

URL = os.environ.get("PDR_TEST_OPENSEARCH_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="needs an OpenSearch at PDR_TEST_OPENSEARCH_URL")
NAME = "pdr-test-properties"


@pytest.fixture
def index(monkeypatch: pytest.MonkeyPatch):  # noqa: ANN201
    from propdocs_core.db import init_db
    from propdocs_engine.cli.seed_all import main as seed_all
    from propdocs_search import index as module

    init_db()
    seed_all()
    monkeypatch.setattr(module.SETTINGS, "OPENSEARCH_URL", URL)
    monkeypatch.setattr(module.SETTINGS, "OPENSEARCH_INDEX", NAME)
    module.client.cache_clear()
    yield module
    module.client().indices.delete(index=f"{NAME}*", ignore=[404])
    module.client.cache_clear()


def _indices(index) -> list[str]:  # noqa: ANN001
    return sorted(index.client().indices.get(index=f"{NAME}*"))


def _query(**fields):  # noqa: ANN202, ANN003
    from propdocs_core.search.contract import ListingQuery, ListingSort

    empty = {"q": None, "has_docs": None, "city": None, "min_sqft": None, "max_sqft": None}
    return ListingQuery(**{**empty, "sort": ListingSort.RELEVANCE, "offset": 0, "limit": 20, **fields})


def test_an_older_index_is_replaced_and_searching_never_stops(index) -> None:  # noqa: ANN001
    from propdocs_core.db import session_scope

    index.client().indices.create(index=NAME, body=index.INDEX_BODY)  # as versions before aliases left it
    index.client().index(index=NAME, id=1, body={"address": "before"}, refresh=True)
    with session_scope() as session:
        assert index.rebuild(session) == 200
    first = _indices(index)
    assert len(first) == 1 and first[0].startswith(f"{NAME}-") and index.document_count() == 200

    totals, done = [], threading.Event()

    def visitor() -> None:
        while not done.is_set():
            totals.append(index.search(_query()).total)

    searching = threading.Thread(target=visitor)
    searching.start()
    try:
        with session_scope() as session:
            for _ in range(3):
                index.rebuild(session)
    finally:
        done.set()
        searching.join()
    assert len(totals) > 10 and set(totals) == {200}  # always a complete index, also while three were built
    assert len(_indices(index)) == 1 and _indices(index) != first


def test_a_failed_rebuild_changes_nothing(index, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    from propdocs_core.db import session_scope

    with session_scope() as session:
        index.rebuild(session)
        live = _indices(index)

        def _power_cut(*_: object) -> None:
            raise RuntimeError("power cut")

        monkeypatch.setattr(index, "_documents", _power_cut)
        with pytest.raises(RuntimeError):
            index.rebuild(session)
    assert _indices(index) == live and index.document_count() == 200


def test_a_hidden_property_leaves_search_and_typos_still_find(index) -> None:  # noqa: ANN001
    from propdocs_core.db import session_scope
    from propdocs_core.models import Property

    with session_scope() as session:
        index.rebuild(session)
        prop = session.get(Property, 1)
        code, city = prop.property_code, prop.city
        assert 1 in index.search(_query(q=code)).ids
        assert index.search(_query(q=city[:-1])).total > 0  # a missing letter
        prop.is_listed = False
        session.flush()
        index.refresh(session, [1])
        assert 1 not in index.search(_query(q=code)).ids and index.document_count() == 199
        prop.is_listed = True
