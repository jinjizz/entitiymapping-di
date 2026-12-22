"""Human-in-the-loop decisions. Every call writes the audit log and teaches the alias memory."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_core import spot_checks
from propdocs_core.constants import EXCLUSIVE_DOC_TYPES, AuditAction, CodeHitKind, DocStatus, MatchMethod
from propdocs_core.models import Alias, Assignment, AuditLog, Document, MatchCandidate, Property
from propdocs_core.publish import refresh_publication
from propdocs_core.text import normalize


class ReviewError(ValueError):
    pass


def _assignments(session: Session, doc_id: int) -> list[Assignment]:
    """Every property this document is filed under, the primary one first."""
    return list(session.scalars(select(Assignment).where(Assignment.document_id == doc_id).order_by(Assignment.id)))


def _current_property(session: Session, doc_id: int) -> int | None:
    assignment = next(iter(_assignments(session, doc_id)), None)
    return assignment.property_id if assignment else None


def _learn_aliases(session: Session, doc: Document, property_id: int) -> None:
    keys = {normalize(doc.file_name.rsplit(".", 1)[0], drop_noise=True)}
    for cand in session.scalars(select(MatchCandidate).where(MatchCandidate.document_id == doc.id)):
        if cand.features.get("code") == CodeHitKind.NEAR and cand.property_id == property_id:
            raw = cand.reason.split("CODE_NEAR(", 1)[-1].split(")", 1)[0].split(":", 1)[-1]
            keys.add(raw.lower())
    for key in filter(None, keys):
        alias = session.scalar(select(Alias).where(Alias.alias_text == key, Alias.doc_type == doc.doc_type))
        if alias is None:
            session.add(Alias(alias_text=key, doc_type=doc.doc_type, property_id=property_id,
                              source_document_id=doc.id))
        else:
            alias.property_id, alias.source_document_id = property_id, doc.id


def _supersede_exclusive(session: Session, doc: Document, property_id: int, actor: str) -> None:
    """Approving one exclusive doc (e.g. the current lease) retires its rivals on that property."""
    if doc.doc_type not in EXCLUSIVE_DOC_TYPES:
        return
    rivals = session.execute(
        select(Document, Assignment).outerjoin(Assignment, Assignment.document_id == Document.id)
        .join(MatchCandidate, (MatchCandidate.document_id == Document.id) & (MatchCandidate.rank == 1))
        .where(Document.id != doc.id, Document.doc_type == doc.doc_type,
               Document.status.in_((DocStatus.CONFLICT, DocStatus.AUTO_ACCEPTED, DocStatus.APPROVED)),
               MatchCandidate.property_id == property_id)
    ).all()
    for rival, assignment in rivals:
        if assignment is not None:
            assignment.superseded_by_document_id = doc.id
        session.add(AuditLog(document_id=rival.id, action=AuditAction.SUPERSEDE, actor=actor, method=MatchMethod.HUMAN,
                             from_status=rival.status, to_status=DocStatus.DISCARDED, from_property_id=property_id,
                             note=f"superseded by document {doc.id}"))
        rival.status = DocStatus.DISCARDED


def assign(session: Session, doc_id: int, property_id: int | None, actor: str, commit: bool = True) -> Document:
    """File under one property: the top candidate (property_id None) or a specific one. Replaces any others."""
    doc = session.get(Document, doc_id)
    if doc is None:
        raise ReviewError(f"document {doc_id} not found")
    if doc.status == DocStatus.ERROR:
        raise ReviewError("unreadable documents cannot be mapped; fix the source file first")
    top = session.scalar(select(MatchCandidate).where(MatchCandidate.document_id == doc_id, MatchCandidate.rank == 1))
    target = property_id or (top.property_id if top else None)
    if target is None or session.get(Property, target) is None:
        raise ReviewError("no property to assign")

    is_correction = top is None or target != top.property_id
    previous_status, previous_property = doc.status, _current_property(session, doc_id)
    current = _assignments(session, doc_id)
    assignment = next((a for a in current if a.property_id == target), current[0] if current else None)
    for other in current:
        if other is not assignment:
            session.delete(other)
    if assignment is None:
        assignment = Assignment(document_id=doc_id, property_id=target, method=MatchMethod.HUMAN)
        session.add(assignment)
    assignment.property_id, assignment.method, assignment.is_human_verified = target, MatchMethod.HUMAN, True
    assignment.superseded_by_document_id = None
    assignment.score = top.score if top and not is_correction else None
    doc.status = DocStatus.APPROVED

    spot_checks.record(session, doc_id, {target}, actor)
    _supersede_exclusive(session, doc, target, actor)
    _learn_aliases(session, doc, target)
    session.add(AuditLog(document_id=doc_id, actor=actor, method=MatchMethod.HUMAN,
                         action=AuditAction.HUMAN_CORRECT if is_correction else AuditAction.HUMAN_APPROVE,
                         from_status=previous_status, to_status=DocStatus.APPROVED,
                         from_property_id=previous_property, to_property_id=target,
                         score=top.score if top else None))
    if commit:
        session.commit()
        refresh_publication(session)
    return doc


def also_covers(session: Session, doc_id: int, property_id: int, actor: str) -> Document:
    """File an approved document under one more property (a lease for five buildings, a rent roll).

    Automatic filing is confirmed first: a person looking at the document and adding to it has checked it."""
    doc = session.get(Document, doc_id)
    if doc is None:
        raise ReviewError(f"document {doc_id} not found")
    if session.get(Property, property_id) is None:
        raise ReviewError("no such property")
    current = _assignments(session, doc_id)
    if not current:
        raise ReviewError("file the document under its first property before adding more")
    if any(a.property_id == property_id for a in current):
        raise ReviewError("the document is already filed under this property")
    session.add(Assignment(document_id=doc_id, property_id=property_id, method=MatchMethod.HUMAN,
                           is_human_verified=True))
    for assignment in current:
        assignment.is_human_verified, assignment.method = True, MatchMethod.HUMAN
    previous, doc.status = doc.status, DocStatus.APPROVED
    spot_checks.record(session, doc_id, {property_id, *(a.property_id for a in current)}, actor)
    session.add(AuditLog(document_id=doc_id, actor=actor, method=MatchMethod.HUMAN, action=AuditAction.HUMAN_ADD,
                         from_status=previous, to_status=DocStatus.APPROVED, to_property_id=property_id,
                         note=f"also covers this property; {len(current) + 1} in all"))
    session.commit()
    refresh_publication(session)
    return doc


def no_longer_covers(session: Session, doc_id: int, property_id: int, actor: str) -> Document:
    """Take a document off one of several properties. The last one is removed by discarding the document."""
    current = _assignments(session, doc_id)
    leaving = next((a for a in current if a.property_id == property_id), None)
    if leaving is None:
        raise ReviewError("the document is not filed under this property")
    if len(current) == 1:
        raise ReviewError("this is its only property; discard the document or assign another instead")
    doc = session.get(Document, doc_id)
    session.delete(leaving)
    session.add(AuditLog(document_id=doc_id, actor=actor, method=MatchMethod.HUMAN, action=AuditAction.HUMAN_REMOVE,
                         from_status=doc.status, to_status=doc.status, from_property_id=property_id))
    session.commit()
    refresh_publication(session)
    return doc


def discard(session: Session, doc_id: int, actor: str, reason: str | None = None, commit: bool = True) -> Document:
    doc = session.get(Document, doc_id)
    if doc is None:
        raise ReviewError(f"document {doc_id} not found")
    previous_status, previous_property = doc.status, _current_property(session, doc_id)
    for assignment in _assignments(session, doc_id):
        session.delete(assignment)
    spot_checks.record(session, doc_id, set(), actor)
    doc.status = DocStatus.DISCARDED
    session.add(AuditLog(document_id=doc_id, action=AuditAction.HUMAN_DISCARD, actor=actor, method=MatchMethod.HUMAN,
                         from_status=previous_status, to_status=DocStatus.DISCARDED,
                         from_property_id=previous_property, note=reason))
    if commit:
        session.commit()
        refresh_publication(session)
    return doc


def bulk(session: Session, doc_ids: list[int], action: str, actor: str) -> dict[str, list]:
    """Apply APPROVE or DISCARD to many docs in one transaction; per-item failures are reported, not fatal."""
    done: list[int] = []
    failed: list[dict] = []
    for doc_id in doc_ids:
        try:
            with session.begin_nested():
                if action == "APPROVE":
                    assign(session, doc_id, None, actor, commit=False)
                else:
                    discard(session, doc_id, actor, commit=False)
            done.append(doc_id)
        except ReviewError as exc:
            failed.append({"document_id": doc_id, "error": str(exc)})
    session.commit()
    refresh_publication(session)
    return {"done": done, "failed": failed}
