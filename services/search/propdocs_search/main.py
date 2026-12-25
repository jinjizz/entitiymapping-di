"""Search service: owns the OpenSearch index and answers listing searches over HTTP.

Endpoints (all JSON):
    GET  /health                  service + cluster health and index size
    POST /v1/listings/search      ListingQuery payload -> {ids, total, backend}
    POST /v1/index/rebuild        rebuild the whole index from the database
    POST /v1/index/properties     {property_ids: [...]} -> refresh just those properties

Run: uvicorn propdocs_search.main:APP --port 8100
"""

import logging

from fastapi import FastAPI, HTTPException, Response
from opensearchpy.exceptions import OpenSearchException
from pydantic import BaseModel, Field

from propdocs_core.db import session_scope
from propdocs_core.logs import configure_logging
from propdocs_core.observability import RequestTrace, render
from propdocs_core.preflight import require_safe_configuration
from propdocs_core.search.contract import ListingQuery, ListingSort
from propdocs_core.service_auth import ServiceGate
from propdocs_search import index
from propdocs_search.config import SEARCH_SETTINGS

configure_logging("search")
LOG = logging.getLogger("search")
MAX_REFRESH_IDS = 10_000


class ListingSearchIn(BaseModel):
    q: str | None = None
    has_docs: bool | None = None
    city: str | None = None
    min_sqft: int | None = Field(None, ge=0)
    max_sqft: int | None = Field(None, ge=0)
    sort: ListingSort = ListingSort.RELEVANCE
    offset: int = Field(0, ge=0)
    limit: int = Field(24, ge=1, le=200)


class RefreshIn(BaseModel):
    property_ids: list[int] = Field(..., max_length=MAX_REFRESH_IDS)


def create_app() -> FastAPI:
    require_safe_configuration(console=False, secrets=False)
    app = FastAPI(title="PropDocs Search", version="2.0.0",
                  description="Typo-tolerant listing search; a rebuildable projection of the PropDocs database.")
    app.add_middleware(ServiceGate)
    app.add_middleware(RequestTrace, service="search")

    @app.get("/health")
    def health() -> dict:
        healthy = index.ping()
        return {"status": "ok", "opensearch": healthy, "index": SEARCH_SETTINGS.OPENSEARCH_INDEX,
                "documents": index.document_count() if healthy else 0}

    @app.get("/health/live")
    def live() -> dict:
        """The process answers. OpenSearch being down must not restart it: the website falls back to SQL."""
        return {"status": "ok"}

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        body, content_type = render()
        return Response(body, media_type=content_type)

    @app.post("/v1/listings/search")
    def search(body: ListingSearchIn) -> dict:
        try:
            hits = index.search(ListingQuery.from_payload(body.model_dump()))
        except OpenSearchException as exc:
            raise HTTPException(503, f"OpenSearch unavailable: {exc}") from exc
        return {"ids": hits.ids, "total": hits.total, "backend": hits.backend}

    @app.post("/v1/index/rebuild")
    def rebuild() -> dict:
        with session_scope() as session:
            indexed = index.rebuild(session)
        LOG.info("index rebuilt: %s properties", indexed)
        return {"indexed": indexed}

    @app.post("/v1/index/properties")
    def refresh(body: RefreshIn) -> dict:
        with session_scope() as session:
            indexed = index.refresh(session, body.property_ids)
        return {"indexed": indexed}

    return app


APP = create_app()
