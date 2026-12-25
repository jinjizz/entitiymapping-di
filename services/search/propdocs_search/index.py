"""The OpenSearch index: fuzzy, typo-tolerant search over listed properties.

The index is a projection of the database (the source of truth). The engine asks for a full rebuild
after every job and the API asks for a per-property refresh after each review decision, so a newly
published document makes its property searchable as 'has documents' immediately.

``OPENSEARCH_INDEX`` is an alias. A rebuild fills a new index behind it and then moves the alias in one step, so
visitors search the old one until the new one is complete, and a rebuild that dies half way changes nothing."""

import logging
import time
import uuid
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
    "settings": {"number_of_shards": SETTINGS.OPENSEARCH_SHARDS, "number_of_replicas": SETTINGS.OPENSEARCH_REPLICAS},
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
    login = (SETTINGS.OPENSEARCH_USER, SETTINGS.OPENSEARCH_PASSWORD) if SETTINGS.OPENSEARCH_USER else None
    trust = {"ca_certs": SETTINGS.OPENSEARCH_CA_FILE} if SETTINGS.OPENSEARCH_CA_FILE else {}
    return OpenSearch(SETTINGS.OPENSEARCH_URL, http_auth=login, timeout=5, max_retries=1, retry_on_timeout=False,
                      **trust)


def ping() -> bool:
    """True when the OpenSearch cluster answers."""
    try:
        return bool(client().ping())
    except Exception:  # noqa: BLE001  (any transport failure means 'down')
        return False


def _documents(session: Session, property_ids: Iterable[int] | None, index: str) -> Iterable[dict]:
    property_ids = None if property_ids is None else list(property_ids)
    published = published_counts(property_ids)
    stmt = (select(Property, published.c.n).outerjoin(published, published.c.property_id == Property.id)
            .where(Property.is_listed.is_(True)))
    if property_ids is not None:
        stmt = stmt.where(Property.id.in_(property_ids))
    for prop, n in session.execute(stmt).yield_per(1000):
        yield {
            "_index": index, "_id": prop.id,
            "address": prop.full_address, "street_name": prop.street_name, "city": prop.city,
            "zipcode": prop.zipcode, "property_code": prop.property_code, "pin": prop.pin,
            "building_sqft": prop.building_sqft, "lot_sqft": prop.lot_sqft, "year_built": prop.year_built,
            "published_docs": n or 0,
        }


def _behind_alias(os_client: OpenSearch) -> list[str]:
    """The index or indices visitors search now. Usually one; none before the first build."""
    if not os_client.indices.exists_alias(name=SETTINGS.OPENSEARCH_INDEX):
        return []
    return sorted(os_client.indices.get_alias(name=SETTINGS.OPENSEARCH_INDEX))


def rebuild(session: Session) -> int:
    """Build a complete new index next to the live one, then switch to it in one step."""
    os_client, alias = client(), SETTINGS.OPENSEARCH_INDEX
    fresh = f"{alias}-{time.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
    os_client.indices.create(index=fresh, body=INDEX_BODY)
    try:
        indexed, _ = helpers.bulk(os_client, _documents(session, None, fresh), request_timeout=60)
        os_client.indices.refresh(index=fresh, request_timeout=60)  # once: after every batch it took minutes
        old = _behind_alias(os_client)
        actions = [{"remove": {"index": name, "alias": alias}} for name in old]
        if not old and os_client.indices.exists(index=alias):  # before aliases, the index itself had this name
            actions.append({"remove_index": {"index": alias}})
        os_client.indices.update_aliases(body={"actions": [*actions, {"add": {"index": fresh, "alias": alias}}]})
    except Exception:
        os_client.indices.delete(index=fresh, ignore=[404])
        raise
    _drop_leftovers(os_client, old)
    return indexed


def _drop_leftovers(os_client: OpenSearch, replaced: list[str]) -> None:
    """Remove the index just replaced. One left by a rebuild that was killed goes after a day."""
    day_ago = (time.time() - 86_400) * 1000
    found = os_client.indices.get(index=f"{SETTINGS.OPENSEARCH_INDEX}-*", ignore=[404])
    for name, about in found.items():
        if not isinstance(about, dict) or "settings" not in about:
            continue
        abandoned = not about.get("aliases") and float(about["settings"]["index"]["creation_date"]) < day_ago
        if name in replaced or abandoned:
            os_client.indices.delete(index=name, ignore=[404])


def refresh(session: Session, property_ids: Iterable[int]) -> int:
    """Update just these properties. One taken off the website also leaves search."""
    os_client, ids = client(), list(property_ids)
    if not _behind_alias(os_client):
        return rebuild(session)
    indexed, _ = helpers.bulk(os_client, _documents(session, ids, SETTINGS.OPENSEARCH_INDEX))
    hidden = session.scalars(select(Property.id).where(Property.id.in_(ids), Property.is_listed.is_(False))).all()
    actions = ({"_op_type": "delete", "_index": SETTINGS.OPENSEARCH_INDEX, "_id": pid} for pid in hidden)
    helpers.bulk(os_client, actions, raise_on_error=False)
    os_client.indices.refresh(index=SETTINGS.OPENSEARCH_INDEX)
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
