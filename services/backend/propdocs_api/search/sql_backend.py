"""SQL listing search: ILIKE over address fields. Always available; the fallback when search is down."""

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from propdocs_core.models import Assignment, Property
from propdocs_core.publish import published_counts
from propdocs_core.search.contract import ListingQuery, ListingSort, SearchHits

BACKEND_NAME = "DB"


def _filtered(query: ListingQuery) -> Select:
    stmt = select(Property.id).where(Property.is_listed.is_(True))
    # Names a column: the website's role may read only some, and EXISTS (SELECT *) asks for all of them.
    has_docs = (select(Assignment.id)
                .where(Assignment.property_id == Property.id, Assignment.is_published.is_(True)).exists())
    if query.q:
        like = f"%{query.q.strip()}%"
        stmt = stmt.where(or_(Property.street_name.ilike(like), Property.city.ilike(like),
                              Property.zipcode.ilike(like), Property.property_code.ilike(like),
                              Property.pin.ilike(like),
                              (Property.street_number + " " + Property.street_name).ilike(like)))
    if query.has_docs is True:
        stmt = stmt.where(has_docs)
    elif query.has_docs is False:
        stmt = stmt.where(~has_docs)
    if query.city:
        stmt = stmt.where(Property.city == query.city)
    if query.min_sqft is not None:
        stmt = stmt.where(Property.building_sqft >= query.min_sqft)
    if query.max_sqft is not None:
        stmt = stmt.where(Property.building_sqft <= query.max_sqft)
    return stmt


def _ordered(stmt: Select, sort: ListingSort) -> Select:
    if sort == ListingSort.DOCS_DESC:  # the only order that needs every count
        published = published_counts()
        return (stmt.outerjoin(published, published.c.property_id == Property.id)
                .order_by(func.coalesce(published.c.n, 0).desc(), Property.city, Property.id))
    order = {
        ListingSort.SIZE_DESC: (Property.building_sqft.desc(),),
        ListingSort.SIZE_ASC: (Property.building_sqft.asc(),),
        ListingSort.NEWEST: (Property.year_built.desc(),),
    }.get(sort, (Property.city, Property.street_name))
    return stmt.order_by(*order, Property.id)


def search(session: Session, query: ListingQuery) -> SearchHits:
    """One page of property ids, and how many there are in all."""
    stmt = _filtered(query)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    ids = session.scalars(_ordered(stmt, query.sort).limit(query.limit).offset(query.offset)).all()
    return SearchHits(ids=list(ids), total=total, backend=BACKEND_NAME)
