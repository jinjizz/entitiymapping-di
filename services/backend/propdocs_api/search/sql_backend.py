"""SQL listing search: ILIKE over address fields. Always available; the fallback when search is down."""

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from propdocs_core.models import Property
from propdocs_core.publish import published_counts
from propdocs_core.search.contract import ListingQuery, ListingSort, SearchHits

BACKEND_NAME = "DB"




def _filtered(query: ListingQuery) -> tuple[Select, object]:
    published = published_counts()
    count = func.coalesce(published.c.n, 0)
    stmt = (select(Property.id).outerjoin(published, published.c.property_id == Property.id)
            .where(Property.is_listed.is_(True)))
    if query.q:
        like = f"%{query.q.strip()}%"
        stmt = stmt.where(or_(Property.street_name.ilike(like), Property.city.ilike(like),
                              Property.zipcode.ilike(like), Property.property_code.ilike(like),
                              Property.pin.ilike(like),
                              (Property.street_number + " " + Property.street_name).ilike(like)))
    if query.has_docs is True:
        stmt = stmt.where(count > 0)
    elif query.has_docs is False:
        stmt = stmt.where(count == 0)
    if query.city:
        stmt = stmt.where(Property.city == query.city)
    if query.min_sqft is not None:
        stmt = stmt.where(Property.building_sqft >= query.min_sqft)
    if query.max_sqft is not None:
        stmt = stmt.where(Property.building_sqft <= query.max_sqft)
    return stmt, count


def _ordered(stmt: Select, count: object, sort: ListingSort) -> Select:
    order = {
        ListingSort.SIZE_DESC: (Property.building_sqft.desc(),),
        ListingSort.SIZE_ASC: (Property.building_sqft.asc(),),
        ListingSort.DOCS_DESC: (count.desc(), Property.city),  # type: ignore[attr-defined]
        ListingSort.NEWEST: (Property.year_built.desc(),),
    }.get(sort, (Property.city, Property.street_name))
    return stmt.order_by(*order, Property.id)


def search(session: Session, query: ListingQuery) -> SearchHits:
    stmt, count = _filtered(query)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    ids = session.scalars(_ordered(stmt, count, query.sort).limit(query.limit).offset(query.offset)).all()
    return SearchHits(ids=list(ids), total=total, backend=BACKEND_NAME)
