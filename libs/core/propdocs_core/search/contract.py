"""The listing-search contract shared by the API (caller) and the search service (provider)."""

from dataclasses import asdict, dataclass
from enum import StrEnum


class ListingSort(StrEnum):
    RELEVANCE = "RELEVANCE"
    SIZE_DESC = "SIZE_DESC"
    SIZE_ASC = "SIZE_ASC"
    DOCS_DESC = "DOCS_DESC"
    NEWEST = "NEWEST"


@dataclass(frozen=True)
class ListingQuery:
    """A listing search: free text plus filters, sort and a page window."""

    q: str | None = None
    has_docs: bool | None = None
    city: str | None = None
    min_sqft: int | None = None
    max_sqft: int | None = None
    sort: ListingSort = ListingSort.RELEVANCE
    offset: int = 0
    limit: int = 24

    def to_payload(self) -> dict:
        """JSON body for the search service."""
        return {**asdict(self), "sort": self.sort.value}

    @classmethod
    def from_payload(cls, payload: dict) -> "ListingQuery":
        """Inverse of :meth:`to_payload`."""
        return cls(**{**payload, "sort": ListingSort(payload.get("sort", ListingSort.RELEVANCE))})


@dataclass(frozen=True)
class SearchHits:
    """Property ids in rank order, the total match count, and which backend answered."""

    ids: list[int]
    total: int
    backend: str
