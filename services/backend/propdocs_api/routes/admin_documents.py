"""Admin document queue: paginated listing, detail, and HITL decisions."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import Response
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
    FiledUnder,
    Lineage,
)
from propdocs_api.search import refresh_properties
from propdocs_api.services import review
from propdocs_api.services.files import pdf_response
from propdocs_api.services.queries import document_rows_stmt, paginate, to_row
from propdocs_core.constants import DocStatus
from propdocs_core.db import get_session
from propdocs_core.models import Assignment, AuditLog, Document, MatchCandidate, Property, Source, SpotCheck
from propdocs_core.storage import ObjectStoreError, get_object_store, object_key

ROUTER = APIRouter(prefix="/api/admin/documents", tags=["admin-documents"])
TEXT_VIEW_CHARS = 20_000  # the console shows the start of the text; matching reads all of it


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
    spot_check: bool = Query(False, description="only automatic filings waiting to be double-checked"),
    params: PageParams = Depends(), session: Session = Depends(get_session),
) -> Page[DocumentRow]:
    stmt = document_rows_stmt(status, doc_type, source_id, q, min_score, max_score, spot_check)
    rows, total = paginate(session, stmt, params)
    return Page(items=[to_row(*r) for r in rows], total=total, page=params.page, page_size=params.page_size)


def _key(sha256: str) -> str | None:
    try:
        return object_key(sha256)
    except ValueError:
        return None


def _stored_in(sha256: str) -> str | None:
    store = get_object_store()
    try:
        return store.kind if store is not None and _key(sha256) and store.exists(sha256) else None
    except ObjectStoreError:
        return None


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
    filed = session.execute(
        select(Assignment, Property).join(Property, Property.id == Assignment.property_id)
        .where(Assignment.document_id == document_id).order_by(Assignment.id)).all()
    assignment = filed[0][0] if filed else None
    waiting = session.scalar(select(SpotCheck.id).where(SpotCheck.document_id == document_id,
                                                        SpotCheck.was_right.is_(None)))
    audit = session.scalars(select(AuditLog).where(AuditLog.document_id == document_id).order_by(AuditLog.id)).all()
    engine_decision = next((a for a in reversed(audit) if a.model_version), None)
    return DocumentDetail(
        document=to_row(doc, source.name, top_code, top_reason), rel_path=doc.rel_path, page_count=doc.page_count,
        text_excerpt=doc.text_excerpt[:TEXT_VIEW_CHARS], ocr_confidence=doc.ocr_confidence, candidates=candidates,
        assignment=AssignmentOut.model_validate(assignment) if assignment else None,
        filed_under=[FiledUnder(property_id=p.id, property_code=p.property_code, address=p.full_address)
                     for _, p in filed],
        is_spot_check=waiting is not None and doc.status == DocStatus.AUTO_ACCEPTED,
        audit=[AuditOut.model_validate(a) for a in audit],
        lineage=Lineage(source=source.name, source_kind=source.kind, sha256=doc.sha256,
                        stored_in=_stored_in(doc.sha256), object_key=_key(doc.sha256),
                        model_version=engine_decision.model_version if engine_decision
                        else (cands[0][0].features or {}).get("matcher") if cands else None,
                        policy_version=engine_decision.policy_version if engine_decision else None),
    )


@ROUTER.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, session: Session = Depends(get_session)) -> DocumentDetail:
    return _detail(session, document_id)


@ROUTER.get("/{document_id}/file")
def document_file(document_id: int, session: Session = Depends(get_session)) -> Response:
    doc = session.get(Document, document_id)
    if doc is None:
        raise HTTPException(404, "document not found")
    return pdf_response(session, doc)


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


@ROUTER.post("/{document_id}/properties/{property_id}", response_model=DocumentDetail)
def add_property(
    document_id: int, property_id: int, background: BackgroundTasks, session: Session = Depends(get_session),
    x_actor: str = Depends(console_actor),
) -> DocumentDetail:
    """File the document under one more property, for documents that cover several."""
    try:
        review.also_covers(session, document_id, property_id, x_actor)
    except review.ReviewError as exc:
        raise HTTPException(409, str(exc)) from exc
    background.add_task(refresh_properties, {property_id})
    return _detail(session, document_id)


@ROUTER.delete("/{document_id}/properties/{property_id}", response_model=DocumentDetail)
def remove_property(
    document_id: int, property_id: int, background: BackgroundTasks, session: Session = Depends(get_session),
    x_actor: str = Depends(console_actor),
) -> DocumentDetail:
    """Take the document off one of the several properties it is filed under."""
    try:
        review.no_longer_covers(session, document_id, property_id, x_actor)
    except review.ReviewError as exc:
        raise HTTPException(409, str(exc)) from exc
    background.add_task(refresh_properties, {property_id})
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
