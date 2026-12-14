"""Listing search for the API: the search service when it is healthy, SQL otherwise. Never fails a request."""

import logging
from collections.abc import Iterable

from sqlalchemy.orm import Session

from propdocs_api.search import sql_backend
from propdocs_core import search as search_client
from propdocs_core.search import ListingQuery, ListingSort, SearchHits

LOG = logging.getLogger(__name__)
__all__ = ["ListingQuery", "ListingSort", "SearchHits", "refresh_properties", "search_listings"]


def search_listings(session: Session, query: ListingQuery) -> SearchHits:
    """Answer a listing search, preferring the search service and degrading to SQL."""
    if search_client.is_configured():
        try:
            return search_client.search_listings(query)
        except search_client.SearchUnavailableError as exc:
            LOG.warning("search service unavailable, falling back to SQL: %s", exc)
    return sql_backend.search(session, query)


def refresh_properties(property_ids: Iterable[int]) -> None:
    """Best-effort index refresh after a review decision (run as a background task)."""
    search_client.request_reindex(property_ids)
