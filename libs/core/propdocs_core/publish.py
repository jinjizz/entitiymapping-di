"""Stage 3 (PUBLISH): an assignment is public only if accepted AND its type passes the policy."""

from collections.abc import Collection, Iterable

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from propdocs_core.constants import ACCEPTED_STATUSES, PUBLIC_DOC_TYPES
from propdocs_core.models import Assignment, Document


def refresh_publication(session: Session, document_ids: Iterable[int] | None = None) -> int:
    """Recompute is_published in two set-based statements and commit. Returns the published count.

    Commits together with what the session already holds, so a decision and its effect on the website are one
    transaction. ``document_ids`` limits the work to those documents; None looks at every assignment."""
    scope = [Assignment.document_id.in_(sorted(document_ids))] if document_ids is not None else []
    publishable = (
        select(Assignment.id)
        .join(Document, Document.id == Assignment.document_id)
        .where(
            Document.status.in_(ACCEPTED_STATUSES),
            Document.doc_type.in_(PUBLIC_DOC_TYPES),
            Assignment.superseded_by_document_id.is_(None),
            *scope,
        )
    )
    # Touch only rows that change: rewriting the whole table on every run would bloat it.
    session.execute(update(Assignment)
                    .where(Assignment.is_published.is_(True), Assignment.id.not_in(publishable), *scope)
                    .values(is_published=False))
    session.execute(update(Assignment).where(Assignment.is_published.is_(False), Assignment.id.in_(publishable))
                    .values(is_published=True))
    session.commit()
    return session.scalar(select(func.count()).where(Assignment.is_published.is_(True))) or 0


def published_counts(property_ids: Collection[int] | None = None):  # noqa: ANN201  (SQLAlchemy subquery)
    """Subquery of (property_id, n) counting each property's published documents. Name the properties when you know
    them: counting everything to show one page is what gets slow with hundreds of thousands of documents.

    Shared by the API (listing cards, facets) and the search service (index documents), so
    "has documents" means the same thing everywhere.
    """
    counts = (select(Assignment.property_id, func.count().label("n"))
              .where(Assignment.is_published.is_(True)).group_by(Assignment.property_id))
    if property_ids is not None:
        counts = counts.where(Assignment.property_id.in_(property_ids))
    return counts.subquery()
