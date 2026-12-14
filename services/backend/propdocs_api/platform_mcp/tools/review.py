"""The review queue, and why the engine routed a document the way it did."""

from sqlalchemy import func, select

from propdocs_api.platform_mcp.tools._shared import address, limited, not_found
from propdocs_core.constants import DocStatus
from propdocs_core.db import SESSION_FACTORY
from propdocs_core.models import AuditLog, Document, MatchCandidate, Property, Source

WAITING = (DocStatus.NEEDS_REVIEW, DocStatus.CONFLICT)


def review_queue(limit: int = 20) -> dict:
    """Documents waiting for a person (needs review or conflict), oldest first, with the engine's top reason.

    Args:
        limit: How many to return, at most 50.
    """
    top = select(MatchCandidate.document_id, MatchCandidate.reason).where(MatchCandidate.rank == 1).subquery()
    with SESSION_FACTORY() as session:
        rows = session.execute(
            select(Document, Source.name, top.c.reason).join(Source, Source.id == Document.source_id)
            .outerjoin(top, top.c.document_id == Document.id)
            .where(Document.status.in_(WAITING)).order_by(Document.updated_at).limit(limited(limit))).all()
        waiting = session.scalar(select(func.count()).where(Document.status.in_(WAITING))) or 0
    return {"waiting": waiting, "items": [
        {"id": d.id, "file_name": d.file_name, "source": source, "folder": d.folder, "doc_type": d.doc_type,
         "status": d.status, "top_score": d.top_score, "reason": reason} for d, source, reason in rows]}


def explain_document(document_id: int) -> dict:
    """Ranked candidate properties with scores and evidence, plus the document's full audit trail.

    Args:
        document_id: The id from review_queue or property_documents.
    """
    with SESSION_FACTORY() as session:
        doc = session.get(Document, document_id)
        if doc is None:
            return not_found("document", document_id)
        candidates = session.execute(
            select(MatchCandidate, Property).join(Property, Property.id == MatchCandidate.property_id)
            .where(MatchCandidate.document_id == document_id).order_by(MatchCandidate.rank)).all()
        trail = session.scalars(
            select(AuditLog).where(AuditLog.document_id == document_id).order_by(AuditLog.id)).all()
    return {
        "document": {"id": doc.id, "file_name": doc.file_name, "folder": doc.folder, "doc_type": doc.doc_type,
                     "status": doc.status, "error_code": doc.error_code, "page_count": doc.page_count},
        "candidates": [{"rank": c.rank, "score": round(c.score, 3), "property_code": p.property_code,
                        "address": address(p), "reason": c.reason, "evidence": c.features} for c, p in candidates],
        "audit": [{"at": a.created_at.isoformat(), "action": a.action, "actor": a.actor, "method": a.method,
                   "from": a.from_status, "to": a.to_status, "note": a.note} for a in trail],
    }
