"""Public listings API: only PUBLISHED documents are ever visible here.

The website's reverse proxy forwards /api/listings/* only; admin routes are unreachable from it."""

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from propdocs_api.schemas.common import Page, PageParams
from propdocs_api.schemas.dto import ListingCard, ListingDetail, PropertyOut, PublishedDocOut
from propdocs_api.search import ListingQuery, ListingSort, search_listings
from propdocs_core.connectors.registry import build_connector
from propdocs_core.db import get_session
from propdocs_core.models import Assignment, Document, Property, Source
from propdocs_core.publish import published_counts

ROUTER = APIRouter(prefix="/api/listings", tags=["listings"])


def _cards(session: Session, ids: list[int]) -> list[ListingCard]:
    if not ids:
        return []
    published = published_counts()
    rows = session.execute(
        select(Property, func.coalesce(published.c.n, 0))
        .outerjoin(published, published.c.property_id == Property.id).where(Property.id.in_(ids))
    ).all()
    by_id = {p.id: ListingCard(**PropertyOut.model_validate(p).model_dump(), published_documents=n) for p, n in rows}
    return [by_id[i] for i in ids if i in by_id]


@ROUTER.get("/properties", response_model=Page[ListingCard])
def list_properties(
    response: Response,
    q: str | None = None,
    has_docs: bool | None = Query(None),
    city: str | None = None,
    min_sqft: int | None = Query(None, ge=0),
    max_sqft: int | None = Query(None, ge=0),
    sort: ListingSort = ListingSort.RELEVANCE,
    params: PageParams = Depends(),
    session: Session = Depends(get_session),
) -> Page[ListingCard]:
    query = ListingQuery(q=q, has_docs=has_docs, city=city, min_sqft=min_sqft, max_sqft=max_sqft, sort=sort,
                         offset=params.offset, limit=params.page_size)
    hits = search_listings(session, query)
    response.headers["X-Search-Backend"] = hits.backend
    return Page(items=_cards(session, hits.ids), total=hits.total, page=params.page, page_size=params.page_size)


@ROUTER.get("/facets")
def facets(session: Session = Depends(get_session)) -> dict:
    listed = Property.is_listed.is_(True)
    cities = session.execute(
        select(Property.city, func.count()).where(listed).group_by(Property.city).order_by(Property.city)
    ).all()
    low, high, total = session.execute(
        select(func.min(Property.building_sqft), func.max(Property.building_sqft), func.count()).where(listed)
    ).one()
    with_docs = session.scalar(
        select(func.count(func.distinct(Assignment.property_id))).where(Assignment.is_published.is_(True))
    ) or 0
    documents = session.scalar(select(func.count()).where(Assignment.is_published.is_(True))) or 0
    return {
        "cities": [{"city": c, "count": n} for c, n in cities],
        "min_sqft": low or 0, "max_sqft": high or 0,
        "properties": total, "properties_with_documents": with_docs, "published_documents": documents,
    }


@ROUTER.get("/properties/{property_id}", response_model=ListingDetail)
def get_property(property_id: int, session: Session = Depends(get_session)) -> ListingDetail:
    prop = session.get(Property, property_id)
    if prop is None or not prop.is_listed:
        raise HTTPException(404, "property not found")
    docs = session.scalars(
        select(Document).join(Assignment, Assignment.document_id == Document.id)
        .where(Assignment.property_id == property_id, Assignment.is_published.is_(True))
        .order_by(Document.doc_type, Document.file_name)
    ).all()
    return ListingDetail(
        property=PropertyOut.model_validate(prop),
        documents=[PublishedDocOut(id=d.id, file_name=d.file_name, doc_type=d.doc_type, page_count=d.page_count,
                                   size_bytes=d.size_bytes) for d in docs],
    )


@ROUTER.get("/documents/{document_id}/file")
def published_file(document_id: int, session: Session = Depends(get_session)) -> FileResponse:
    assignment = session.scalar(select(Assignment).where(Assignment.document_id == document_id))
    if assignment is None or not assignment.is_published:
        raise HTTPException(404, "document not published")
    doc = session.get(Document, document_id)
    path = build_connector(session.get(Source, doc.source_id)).local_path(doc.rel_path)
    return FileResponse(path, media_type="application/pdf", filename=doc.file_name,
                        content_disposition_type="inline")
