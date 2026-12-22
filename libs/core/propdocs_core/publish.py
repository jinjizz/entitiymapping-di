"""Stage 3 (PUBLISH): an assignment is public only if accepted AND its type passes the policy."""

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from propdocs_core.constants import ACCEPTED_STATUSES, PUBLIC_DOC_TYPES
from propdocs_core.models import Assignment, Document


def refresh_publication(session: Session) -> int:
    """Recompute is_published for every assignment in two set-based statements. Returns published count."""
    publishable = (
        select(Assignment.id)
        .join(Document, Document.id == Assignment.document_id)
        .where(
            Document.status.in_(ACCEPTED_STATUSES),
            Document.doc_type.in_(PUBLIC_DOC_TYPES),
            Assignment.superseded_by_document_id.is_(None),
        )
    )
    # Touch only rows that change: rewriting the whole table on every run would bloat it.
    session.execute(update(Assignment).where(Assignment.is_published.is_(True), Assignment.id.not_in(publishable))
                    .values(is_published=False))
    session.execute(update(Assignment).where(Assignment.is_published.is_(False), Assignment.id.in_(publishable))
                    .values(is_published=True))
    session.commit()
    return session.scalar(select(func.count()).where(Assignment.is_published.is_(True))) or 0


def published_counts():  # noqa: ANN201  (SQLAlchemy subquery)
    """Subquery of (property_id, n) counting each property's published documents.

    Shared by the API (listing cards, facets) and the search service (index documents), so
    "has documents" means the same thing everywhere.
    """
    return (
        select(Assignment.property_id, func.count().label("n"))
        .where(Assignment.is_published.is_(True))
        .group_by(Assignment.property_id)
        .subquery()
    )
