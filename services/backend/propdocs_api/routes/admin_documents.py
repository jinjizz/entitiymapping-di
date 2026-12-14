"""Admin document queue: paginated listing, detail, and HITL decisions."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_api.identity.session import console_actor
from propdocs_api.schemas.common import Page, PageParams
from propdocs_api.schemas.dto import (
    AssignIn,
    AssignmentOut,
    AuditOut,
    BulkIn,
    CandidateOut,
    DiscardIn,
    DocumentDetail,
    DocumentRow,
)
from propdocs_api.search import refresh_properties
from propdocs_api.services import review
from propdocs_api.services.queries import document_rows_stmt, paginate, to_row
from propdocs_core.connectors.registry import build_connector
from propdocs_core.db import get_session
from propdocs_core.models import Assignment, AuditLog, Document, MatchCandidate, Property, Source

ROUTER = APIRouter(prefix="/api/admin/documents", tags=["admin-documents"])


def _actor(body_actor: str, header_actor: str | None) -> str:
    """Identity: the signed-in person (or, in demo mode, the console's X-Actor header); the body is a fallback."""
    return (header_actor or "").strip()[:120] or body_actor


def _touched(session: Session, document_ids: list[int]) -> set[int]:
    """Properties whose public document set may change with a decision on these documents."""
    ids = set(session.scalars(select(Assignment.property_id).where(Assignment.document_id.in_(document_ids))))
    ids |= set(session.scalars(select(MatchCandidate.property_id).where(MatchCandidate.document_id.in_(document_ids))))
    return ids


@ROUTER.get("", response_model=Page[DocumentRow])
def list_documents(
    status: list[str] | None = Query(None), doc_type: list[str] | None = Query(None),
    source_id: int | None = None, q: str | None = None,
    min_score: float | None = Query(None, ge=0, le=1), max_score: float | None = Query(None, ge=0, le=1),
    params: PageParams = Depends(), session: Session = Depends(get_session),
) -> Page[DocumentRow]:
    stmt = document_rows_stmt(status, doc_type, source_id, q, min_score, max_score)
    rows, total = paginate(session, stmt, params)
    return Page(items=[to_row(*r) for r in rows], total=total, page=params.page, page_size=params.page_size)


def _detail(session: Session, document_id: int) -> DocumentDetail:
    doc = session.get(Document, document_id)
    if doc is None:
        raise HTTPException(404, "document not found")
    source = session.get(Source, doc.source_id)
    cands = session.execute(
        select(MatchCandidate, Property).join(Property, Property.id == MatchCandidate.property_id)
        .where(MatchCandidate.document_id == document_id).order_by(MatchCandidate.rank)
    ).all()
    candidates = [
        CandidateOut(**CandidateOut.model_validate(c).model_dump(exclude={"property_code", "address"}),
                     property_code=p.property_code, address=p.full_address)
        for c, p in cands
    ]
    top_code = candidates[0].property_code if candidates else None
    top_reason = candidates[0].reason if candidates else None
    assignment = session.scalar(select(Assignment).where(Assignment.document_id == document_id))
    audit = session.scalars(select(AuditLog).where(AuditLog.document_id == document_id).order_by(AuditLog.id)).all()
    return DocumentDetail(
        document=to_row(doc, source.name, top_code, top_reason), rel_path=doc.rel_path, page_count=doc.page_count,
        text_excerpt=doc.text_excerpt, candidates=candidates,
        assignment=AssignmentOut.model_validate(assignment) if assignment else None,
        audit=[AuditOut.model_validate(a) for a in audit],
    )


@ROUTER.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, session: Session = Depends(get_session)) -> DocumentDetail:
    return _detail(session, document_id)


@ROUTER.get("/{document_id}/file")
def document_file(document_id: int, session: Session = Depends(get_session)) -> FileResponse:
    doc = session.get(Document, document_id)
    if doc is None:
        raise HTTPException(404, "document not found")
    path = build_connector(session.get(Source, doc.source_id)).local_path(doc.rel_path)
    return FileResponse(path, media_type="application/pdf", content_disposition_type="inline")


@ROUTER.post("/{document_id}/assign", response_model=DocumentDetail)
def assign_document(
    document_id: int, background: BackgroundTasks, body: AssignIn, session: Session = Depends(get_session),
    x_actor: str = Depends(console_actor),
) -> DocumentDetail:
    touched = _touched(session, [document_id])
    try:
        review.assign(session, document_id, body.property_id, _actor(body.actor, x_actor))
    except review.ReviewError as exc:
        raise HTTPException(409, str(exc)) from exc
    background.add_task(refresh_properties, touched | _touched(session, [document_id]))
    return _detail(session, document_id)


@ROUTER.post("/{document_id}/discard", response_model=DocumentDetail)
def discard_document(
    document_id: int, background: BackgroundTasks, body: DiscardIn, session: Session = Depends(get_session),
    x_actor: str = Depends(console_actor),
) -> DocumentDetail:
    touched = _touched(session, [document_id])
    try:
        review.discard(session, document_id, _actor(body.actor, x_actor), body.reason)
    except review.ReviewError as exc:
        raise HTTPException(409, str(exc)) from exc
    background.add_task(refresh_properties, touched)
    return _detail(session, document_id)


@ROUTER.post("/bulk")
def bulk_action(
    body: BulkIn, background: BackgroundTasks, session: Session = Depends(get_session),
    x_actor: str = Depends(console_actor),
) -> dict:
    touched = _touched(session, body.document_ids)
    result = review.bulk(session, body.document_ids, body.action, _actor(body.actor, x_actor))
    background.add_task(refresh_properties, touched)
    return result
