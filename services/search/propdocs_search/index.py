"""The OpenSearch index: fuzzy, typo-tolerant search over listed properties.

The index is a projection of the database (the source of truth). The engine asks for a full rebuild
after every job and the API asks for a per-property refresh after each review decision, so a newly
published document makes its property searchable as 'has documents' immediately."""

import logging
from collections.abc import Iterable
from functools import lru_cache

from opensearchpy import OpenSearch, helpers
from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_core.models import Property
from propdocs_core.publish import published_counts
from propdocs_core.search.contract import ListingQuery, ListingSort, SearchHits
from propdocs_search.config import SEARCH_SETTINGS as SETTINGS

LOG = logging.getLogger(__name__)
BACKEND_NAME = "OPENSEARCH"
TEXT_WITH_RAW = {"type": "text", "fields": {"raw": {"type": "keyword"}}}
INDEX_BODY = {
    "settings": {"number_of_shards": 1, "number_of_replicas": 0},
    "mappings": {
        "properties": {
            "address": {"type": "text"},
            "street_name": TEXT_WITH_RAW,
            "city": TEXT_WITH_RAW,
            "zipcode": {"type": "text"},
            "property_code": {"type": "text"},
            "pin": {"type": "text"},
            "building_sqft": {"type": "integer"},
            "lot_sqft": {"type": "integer"},
            "year_built": {"type": "integer"},
            "published_docs": {"type": "integer"},
        }
    },
}
SORTS = {
    ListingSort.SIZE_DESC: [{"building_sqft": "desc"}],
    ListingSort.SIZE_ASC: [{"building_sqft": "asc"}],
    ListingSort.DOCS_DESC: [{"published_docs": "desc"}, {"city.raw": "asc"}],
    ListingSort.NEWEST: [{"year_built": "desc"}],
}


@lru_cache(maxsize=1)
def client() -> OpenSearch:
    return OpenSearch(SETTINGS.OPENSEARCH_URL, timeout=5, max_retries=1, retry_on_timeout=False)


def ping() -> bool:
    """True when the OpenSearch cluster answers."""
    try:
        return bool(client().ping())
    except Exception:  # noqa: BLE001  (any transport failure means 'down')
        return False


def _documents(session: Session, property_ids: Iterable[int] | None) -> Iterable[dict]:
    published = published_counts()
    stmt = (select(Property, published.c.n).outerjoin(published, published.c.property_id == Property.id)
            .where(Property.is_listed.is_(True)))
    if property_ids is not None:
        stmt = stmt.where(Property.id.in_(list(property_ids)))
    for prop, n in session.execute(stmt).yield_per(1000):
        yield {
            "_index": SETTINGS.OPENSEARCH_INDEX, "_id": prop.id,
            "address": prop.full_address, "street_name": prop.street_name, "city": prop.city,
            "zipcode": prop.zipcode, "property_code": prop.property_code, "pin": prop.pin,
            "building_sqft": prop.building_sqft, "lot_sqft": prop.lot_sqft, "year_built": prop.year_built,
            "published_docs": n or 0,
        }


def reindex(session: Session, property_ids: Iterable[int] | None = None) -> int:
    """Full rebuild when property_ids is None, otherwise an upsert of just those properties."""
    os_client = client()
    if property_ids is None and os_client.indices.exists(index=SETTINGS.OPENSEARCH_INDEX):
        os_client.indices.delete(index=SETTINGS.OPENSEARCH_INDEX)
    if not os_client.indices.exists(index=SETTINGS.OPENSEARCH_INDEX):
        os_client.indices.create(index=SETTINGS.OPENSEARCH_INDEX, body=INDEX_BODY)
    indexed, _ = helpers.bulk(os_client, _documents(session, property_ids), refresh="wait_for")
    if property_ids is not None:
        # A property taken off the website must also leave search, or visitors would still find it.
        hidden = session.scalars(select(Property.id).where(Property.id.in_(list(property_ids)),
                                                           Property.is_listed.is_(False))).all()
        actions = ({"_op_type": "delete", "_index": SETTINGS.OPENSEARCH_INDEX, "_id": pid} for pid in hidden)
        helpers.bulk(os_client, actions, refresh="wait_for", raise_on_error=False)
    return indexed


def _body(query: ListingQuery) -> dict:
    must: list[dict] = [{"match_all": {}}]
    if query.q:
        must = [{"multi_match": {
            "query": query.q.strip(), "fuzziness": "AUTO", "operator": "and",
            "fields": ["address^3", "street_name^2", "city", "zipcode", "property_code^4", "pin^4"],
        }}]
    filters: list[dict] = []
    if query.has_docs is True:
        filters.append({"range": {"published_docs": {"gt": 0}}})
    elif query.has_docs is False:
        filters.append({"term": {"published_docs": 0}})
    if query.city:
        filters.append({"term": {"city.raw": query.city}})
    if query.min_sqft is not None or query.max_sqft is not None:
        filters.append({"range": {"building_sqft": {"gte": query.min_sqft, "lte": query.max_sqft}}})
    default_sort = ["_score", {"city.raw": "asc"}] if query.q else [{"city.raw": "asc"}, {"street_name.raw": "asc"}]
    return {
        "query": {"bool": {"must": must, "filter": filters}},
        "sort": SORTS.get(query.sort, default_sort),
        "from": query.offset, "size": query.limit, "track_total_hits": True, "_source": False,
    }


def document_count() -> int:
    """Number of properties in the index (0 when the index does not exist yet)."""
    if not client().indices.exists(index=SETTINGS.OPENSEARCH_INDEX):
        return 0
    return int(client().count(index=SETTINGS.OPENSEARCH_INDEX)["count"])


def search(query: ListingQuery) -> SearchHits:
    """Run a listing query. Raises opensearchpy transport errors when the cluster is down."""
    result = client().search(index=SETTINGS.OPENSEARCH_INDEX, body=_body(query))
    hits = result["hits"]
    return SearchHits(ids=[int(h["_id"]) for h in hits["hits"]], total=hits["total"]["value"], backend=BACKEND_NAME)
