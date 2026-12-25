"""HTTP client for the search service.

The database is the system of record; the search index is a projection of it. Callers therefore
treat the search service as optional: queries raise :class:`SearchUnavailableError` so the API can fall
back to SQL, and index updates are best effort (a missed update is repaired by the next rebuild
after every pipeline job).
"""

import logging
from collections.abc import Iterable

import httpx

from propdocs_core.config import SETTINGS
from propdocs_core.observability import outgoing_headers
from propdocs_core.search.contract import ListingQuery, SearchHits

LOG = logging.getLogger(__name__)


class SearchUnavailableError(RuntimeError):
    """The search service is not configured, unreachable, or returned an error."""


def is_configured() -> bool:
    return bool(SETTINGS.SEARCH_SERVICE_URL)


def _url(path: str) -> str:
    return f"{SETTINGS.SEARCH_SERVICE_URL.rstrip('/')}{path}"


def search_listings(query: ListingQuery) -> SearchHits:
    """Run a listing search on the search service.

    Raises:
        SearchUnavailableError: when the service is not configured or the call fails.
    """
    if not is_configured():
        raise SearchUnavailableError("search service not configured")
    try:
        response = httpx.post(_url("/v1/listings/search"), json=query.to_payload(), headers=outgoing_headers(),
                              timeout=SETTINGS.SEARCH_TIMEOUT_SECONDS)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise SearchUnavailableError(str(exc)) from exc
    body = response.json()
    return SearchHits(ids=body["ids"], total=body["total"], backend=body["backend"])


def request_reindex(property_ids: Iterable[int] | None = None) -> bool:
    """Ask the search service to rebuild the index (all properties) or refresh some properties.

    Returns:
        True if the service accepted the request; False when it is not configured or failed.
    """
    if not is_configured():
        return False
    ids = None if property_ids is None else sorted(set(property_ids))
    path, body = ("/v1/index/rebuild", {}) if ids is None else ("/v1/index/properties", {"property_ids": ids})
    try:
        httpx.post(_url(path), json=body, headers=outgoing_headers(),
                   timeout=max(SETTINGS.SEARCH_TIMEOUT_SECONDS, 30.0)).raise_for_status()
        return True
    except httpx.HTTPError as exc:
        LOG.warning("search reindex request failed: %s", exc)
        return False


def health() -> dict:
    """Health summary for the console's system page. Never raises."""
    if not is_configured():
        return {"backend": "DB", "healthy": True, "detail": "SQL search (no search service configured)"}
    try:
        response = httpx.get(_url("/health"), timeout=SETTINGS.SEARCH_TIMEOUT_SECONDS)
        body = response.json()
        healthy = response.status_code == 200 and body.get("opensearch") is True
        detail = f"{SETTINGS.SEARCH_SERVICE_URL} · index {body.get('index')} · {body.get('documents', 0)} docs"
        return {"backend": "OPENSEARCH", "healthy": healthy,
                "detail": detail if healthy else "search service up, OpenSearch unreachable: serving SQL fallback"}
    except (httpx.HTTPError, ValueError):
        return {"backend": "OPENSEARCH", "healthy": False, "detail": "search service unreachable: serving SQL fallback"}
