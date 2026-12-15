"""The console's property list: one row per building with its document counts, filtered, sorted and paged in SQL.

Counts mean the same as everywhere else: "on the website" is ``published_counts`` (the publish policy's own
subquery), "filed" is an accepted document, "waiting" is a document in review whose best candidate is this building.
"""

from dataclasses import dataclass

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session

from propdocs_api.schemas.common import PageParams
from propdocs_api.schemas.dto import PropertyOut
from propdocs_api.services.queries import paginate
from propdocs_core.constants import ACCEPTED_STATUSES, DocStatus
from propdocs_core.models import Assignment, Document, MatchCandidate, Property
from propdocs_core.publish import published_counts

# Which buildings a state chip selects. "attention" is the default order's meaning, not a filter.
STATES = ("all", "gaps", "waiting", "complete", "hidden")
SORTS = {
    "attention": "Needs attention first",
    "address": "Address",
    "city": "City",
    "documents": "Most documents",
    "size": "Largest building",
    "newest": "Newest building",
}


@dataclass
class PropertyFilters:
    q: str | None = None
    state: str = "all"
    city: str | None = None
    doc_type: str | None = None
    missing_type: bool = False
    sort: str = "attention"


def _counts():  # noqa: ANN202  (three SQLAlchemy subqueries)
    published = published_counts()
    accepted = (select(Assignment.property_id, func.count().label("n"))
                .join(Document, Document.id == Assignment.document_id)
                .where(Document.status.in_(ACCEPTED_STATUSES)).group_by(Assignment.property_id).subquery())
    waiting = (select(MatchCandidate.property_id, func.count().label("n"))
               .join(Document, Document.id == MatchCandidate.document_id)
               .where(MatchCandidate.rank == 1, Document.status.in_((DocStatus.NEEDS_REVIEW, DocStatus.CONFLICT)))
               .group_by(MatchCandidate.property_id).subquery())
    return published, accepted, waiting


def _has_type(doc_type: str):  # noqa: ANN202  (SQL expression)
    """True when the building has an accepted document of this type."""
    return exists().where(Assignment.property_id == Property.id, Assignment.document_id == Document.id,
                          Document.status.in_(ACCEPTED_STATUSES), Document.doc_type == doc_type)


def property_list(session: Session, f: PropertyFilters, params: PageParams) -> dict:
    """A page of buildings for the console, plus facet counts for the chips and filters (before the state chip)."""
    published, accepted, waiting = _counts()
    n_pub, n_acc, n_wait = (func.coalesce(published.c.n, 0), func.coalesce(accepted.c.n, 0),
                            func.coalesce(waiting.c.n, 0))

    def joined(stmt):  # noqa: ANN001, ANN202
        return (stmt.outerjoin(published, published.c.property_id == Property.id)
                .outerjoin(accepted, accepted.c.property_id == Property.id)
                .outerjoin(waiting, waiting.c.property_id == Property.id))

    base = []
    if f.q:
        like = f"%{f.q.strip()}%"
        base.append(or_(Property.property_code.ilike(like), Property.street_name.ilike(like),
                        (Property.street_number + " " + Property.street_name).ilike(like),
                        Property.city.ilike(like), Property.pin.ilike(like), Property.zipcode.ilike(like)))
    if f.city:
        base.append(Property.city == f.city)
    if f.doc_type:
        base.append(~_has_type(f.doc_type) if f.missing_type else _has_type(f.doc_type))

    state_rule = {
        "gaps": and_(Property.is_listed.is_(True), n_pub == 0),
        "waiting": n_wait > 0,
        "complete": n_pub > 0,
        "hidden": Property.is_listed.is_(False),
    }
    facets_stmt = joined(select(
        func.count(),
        *(func.coalesce(func.sum(func.cast(rule, Property.id.type)), 0) for rule in state_rule.values()),
    ).select_from(Property)).where(*base)
    total_all, *state_counts = session.execute(facets_stmt).one()

    order = {
        "attention": (n_wait.desc(), n_pub.asc(), Property.id),
        "address": (Property.street_name, Property.street_number),
        "city": (Property.city, Property.street_name),
        "documents": (n_acc.desc(), Property.id),
        "size": (Property.building_sqft.desc(), Property.id),
        "newest": (Property.year_built.desc(), Property.id),
    }.get(f.sort, (n_wait.desc(), n_pub.asc(), Property.id))
    stmt = joined(select(Property, n_pub, n_acc, n_wait)).where(*base)
    if f.state in state_rule:
        stmt = stmt.where(state_rule[f.state])
    rows, total = paginate(session, stmt.order_by(*order), params)

    # The document types each building on this page has, for the row's small type icons.
    ids = [p.id for p, *_ in rows]
    types: dict[int, list[str]] = {}
    if ids:
        for pid, doc_type in session.execute(
            select(Assignment.property_id, Document.doc_type).distinct()
            .join(Document, Document.id == Assignment.document_id)
            .where(Assignment.property_id.in_(ids), Document.status.in_(ACCEPTED_STATUSES))
        ):
            types.setdefault(pid, []).append(doc_type)

    cities = session.execute(select(Property.city, func.count()).group_by(Property.city).order_by(Property.city)).all()
    return {
        "items": [{"property": PropertyOut.model_validate(p).model_dump(), "published_documents": a,
                   "accepted_documents": b, "pending_review": c, "doc_types": sorted(types.get(p.id, []))}
                  for p, a, b, c in rows],
        "total": total, "page": params.page, "page_size": params.page_size,
        "facets": {"states": dict(zip(("all", *state_rule), (total_all, *state_counts), strict=True)),
                   "cities": [{"city": c, "count": n} for c, n in cities]},
    }
