"""Dashboard metrics: pipeline health and the business KPI (listing gaps)."""

from datetime import UTC, datetime

from sqlalchemy import distinct, func, or_, select
from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.constants import ACCEPTED_STATUSES, EXCLUSIVE_DOC_TYPES, PUBLIC_DOC_TYPES, DocStatus, MatchMethod
from propdocs_core.models import Alias, Assignment, AuditLog, Document, Property


def dashboard(session: Session) -> dict:
    by_status = dict(session.execute(select(Document.status, func.count()).group_by(Document.status)).all())
    by_type = dict(session.execute(select(Document.doc_type, func.count()).group_by(Document.doc_type)).all())
    listed = session.scalar(select(func.count()).where(Property.is_listed.is_(True))) or 0
    with_docs = session.scalar(
        select(func.count(distinct(Assignment.property_id))).where(Assignment.is_published.is_(True))
    ) or 0
    human = session.scalar(select(func.count()).where(AuditLog.method == MatchMethod.HUMAN)) or 0
    return {
        **monitoring(session, by_status),
        "documents_total": sum(by_status.values()),
        "by_status": by_status,
        "by_doc_type": by_type,
        "listed_properties": listed,
        "properties_with_public_docs": with_docs,
        "listing_gaps": listed - with_docs,
        "published_documents": session.scalar(
            select(func.count(distinct(Assignment.document_id))).where(Assignment.is_published.is_(True))) or 0,
        "human_decisions": human,
        "aliases_learned": session.scalar(select(func.count()).select_from(Alias)) or 0,
    }


def published_without_approval(session: Session) -> int:
    """The hard invariant: a published document must be accepted and of a public type. Must always be 0."""
    return session.scalar(
        select(func.count()).select_from(Assignment).join(Document, Document.id == Assignment.document_id)
        .where(Assignment.is_published.is_(True),
               or_(Document.status.not_in(ACCEPTED_STATUSES), Document.doc_type.not_in(PUBLIC_DOC_TYPES)))
    ) or 0


def monitoring(session: Session, by_status: dict[str, int]) -> dict:
    """Operational health: the numbers an on-call engineer and an auditor both watch."""
    resolved = sum(v for k, v in by_status.items() if k not in (DocStatus.NEW, DocStatus.EXTRACTED, DocStatus.ERROR))
    oldest = session.scalar(
        select(func.min(Document.updated_at)).where(Document.status.in_((DocStatus.NEEDS_REVIEW, DocStatus.CONFLICT)))
    )
    if oldest is not None and oldest.tzinfo is None:
        oldest = oldest.replace(tzinfo=UTC)
    return {
        "auto_match_rate": round(by_status.get(DocStatus.AUTO_ACCEPTED, 0) / resolved, 4) if resolved else 0.0,
        "review_queue_oldest_minutes": round((datetime.now(UTC) - oldest).total_seconds() / 60, 1) if oldest else 0,
        "published_without_approval": published_without_approval(session),
    }


def settings_view() -> dict:
    return {
        "AUTO_ACCEPT_THRESHOLD": SETTINGS.AUTO_ACCEPT_THRESHOLD,
        "REVIEW_THRESHOLD": SETTINGS.REVIEW_THRESHOLD,
        "AMBIGUITY_MARGIN": SETTINGS.AMBIGUITY_MARGIN,
        "TOP_K_CANDIDATES": SETTINGS.TOP_K_CANDIDATES,
        "PUBLIC_DOC_TYPES": sorted(PUBLIC_DOC_TYPES),
        "EXCLUSIVE_DOC_TYPES": sorted(EXCLUSIVE_DOC_TYPES),
        "DEFAULT_PAGE_SIZE": SETTINGS.DEFAULT_PAGE_SIZE,
    }
