"""Public listings API: only PUBLISHED documents are ever visible here.

The website's reverse proxy forwards /api/listings/* only; admin routes are unreachable from it. On Postgres these
requests also run as a role that row-level security limits to what is published (``propdocs_core.security``), so read
only the columns that role may see."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from propdocs_api.schemas.common import Page, PageParams
from propdocs_api.schemas.dto import ListingCard, ListingDetail, PropertyOut, PublishedDocOut
from propdocs_api.search import ListingQuery, ListingSort, search_listings
from propdocs_api.services.answers import public_answer, unchanged
from propdocs_api.services.files import file_headers, pdf_response
from propdocs_core.db import get_public_session
from propdocs_core.models import Assignment, Document, Property
from propdocs_core.publish import published_counts

ROUTER = APIRouter(prefix="/api/listings", tags=["listings"])
MAX_QUERY_CHARS = 120
# All a published document needs to be listed and served. Its text stays where it is.
_PUBLIC_COLUMNS = load_only(Document.id, Document.source_id, Document.rel_path, Document.file_name, Document.sha256,
                            Document.size_bytes, Document.page_count, Document.doc_type)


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
    request: Request,
    q: str | None = Query(None, max_length=MAX_QUERY_CHARS),
    has_docs: bool | None = Query(None),
    city: str | None = None,
    min_sqft: int | None = Query(None, ge=0),
    max_sqft: int | None = Query(None, ge=0),
    sort: ListingSort = ListingSort.RELEVANCE,
    params: PageParams = Depends(),
    session: Session = Depends(get_public_session),
) -> Response:
    """Listed properties, searched, filtered, sorted and paged."""
    query = ListingQuery(q=q, has_docs=has_docs, city=city, min_sqft=min_sqft, max_sqft=max_sqft, sort=sort,
                         offset=params.offset, limit=params.page_size)

    def compute() -> dict:
        hits = search_listings(session, query)
        page = Page(items=_cards(session, hits.ids), total=hits.total, page=params.page, page_size=params.page_size)
        return {**page.model_dump(mode="json"), "backend": hits.backend}

    return public_answer(request, f"properties {query!r}", compute,
                         lambda value: {"X-Search-Backend": value.pop("backend")})


@ROUTER.get("/facets")
def facets(request: Request, session: Session = Depends(get_public_session)) -> Response:
    """What the website's filters offer, with counts."""
    return public_answer(request, "facets", lambda: _facets(session))


def _facets(session: Session) -> dict:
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
    documents = session.scalar(
        select(func.count(func.distinct(Assignment.document_id))).where(Assignment.is_published.is_(True))) or 0
    return {
        "cities": [{"city": c, "count": n} for c, n in cities],
        "min_sqft": low or 0, "max_sqft": high or 0,
        "properties": total, "properties_with_documents": with_docs, "published_documents": documents,
    }


@ROUTER.get("/properties/{property_id}", response_model=ListingDetail)
def get_property(property_id: int, request: Request, session: Session = Depends(get_public_session)) -> Response:
    """One property and its public documents."""
    return public_answer(request, f"property {property_id}", lambda: _detail(session, property_id))


def _detail(session: Session, property_id: int) -> ListingDetail:
    prop = session.get(Property, property_id)
    if prop is None or not prop.is_listed:
        raise HTTPException(404, "property not found")
    docs = session.scalars(
        select(Document).options(_PUBLIC_COLUMNS).join(Assignment, Assignment.document_id == Document.id)
        .where(Assignment.property_id == property_id, Assignment.is_published.is_(True))
        .order_by(Document.doc_type, Document.file_name)
    ).all()
    return ListingDetail(
        property=PropertyOut.model_validate(prop),
        documents=[PublishedDocOut(id=d.id, file_name=d.file_name, doc_type=d.doc_type, page_count=d.page_count,
                                   size_bytes=d.size_bytes) for d in docs],
    )


@ROUTER.get("/documents/{document_id}/file")
def published_file(document_id: int, request: Request, session: Session = Depends(get_public_session)) -> Response:
    """The PDF of a published document. Whether it is public is asked of the database every time, never of a cache."""
    doc = session.scalar(select(Document).options(_PUBLIC_COLUMNS).where(
        Document.id == document_id,
        Document.id.in_(select(Assignment.document_id).where(Assignment.is_published.is_(True)))))
    if doc is None:
        raise HTTPException(404, "document not published")
    if doc.sha256 and unchanged(request, f'"{doc.sha256}"'):
        return Response(status_code=304, headers=file_headers(doc))
    return pdf_response(session, doc, doc.file_name)
