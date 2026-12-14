"""Properties and the documents mapped to them."""

from sqlalchemy import func, or_, select

from propdocs_api.platform_mcp.tools._shared import address, limited, not_found
from propdocs_core.db import SESSION_FACTORY
from propdocs_core.models import Assignment, Document, Property


def search_properties(query: str, limit: int = 10) -> dict:
    """Find properties by street, city, ZIP, property code or parcel number.

    Args:
        query: Free text, e.g. "19726 10th" or "98001-900240".
        limit: How many to return, at most 50.
    """
    like = f"%{query.strip()}%"
    published = (select(Assignment.property_id, func.count().label("n"))
                 .where(Assignment.is_published.is_(True)).group_by(Assignment.property_id).subquery())
    matches = or_(Property.street_name.ilike(like), Property.city.ilike(like), Property.zipcode.ilike(like),
                  Property.property_code.ilike(like), Property.pin.ilike(like),
                  (Property.street_number + " " + Property.street_name).ilike(like))
    with SESSION_FACTORY() as session:
        rows = session.execute(
            select(Property, func.coalesce(published.c.n, 0))
            .outerjoin(published, published.c.property_id == Property.id)
            .where(matches).order_by(Property.id).limit(limited(limit))).all()
    return {"properties": [{"id": p.id, "property_code": p.property_code, "address": address(p),
                            "building_sqft": p.building_sqft, "published_documents": n} for p, n in rows]}


def property_documents(property_id: int) -> dict:
    """Every document mapped to one property: type, status, how it was matched, and whether it is public.

    Args:
        property_id: The id from search_properties.
    """
    with SESSION_FACTORY() as session:
        prop = session.get(Property, property_id)
        if prop is None:
            return not_found("property", property_id)
        rows = session.execute(
            select(Document, Assignment).join(Assignment, Assignment.document_id == Document.id)
            .where(Assignment.property_id == property_id).order_by(Document.id)).all()
    return {
        "property": {"id": prop.id, "code": prop.property_code, "address": address(prop)},
        "documents": [{"id": d.id, "file_name": d.file_name, "doc_type": d.doc_type, "status": d.status,
                       "method": a.method, "score": a.score, "human_verified": a.is_human_verified,
                       "public": a.is_published} for d, a in rows],
    }
