"""Search contract and client. The search service itself lives in services/search."""

from propdocs_core.search.client import SearchUnavailableError, health, is_configured, request_reindex, search_listings
from propdocs_core.search.contract import ListingQuery, ListingSort, SearchHits

__all__ = [
    "ListingQuery", "ListingSort", "SearchHits", "SearchUnavailableError", "health", "is_configured", "request_reindex",
    "search_listings",
]
