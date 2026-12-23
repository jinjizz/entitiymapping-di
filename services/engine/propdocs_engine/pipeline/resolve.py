"""Stage 2 (RESOLVE): score extracted documents, route them, flag conflicts. Batched for scale."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from propdocs_core import spot_checks
from propdocs_core.config import SETTINGS
from propdocs_core.constants import (
    ACCEPTED_STATUSES,
    ENGINE_ACTOR,
    EXCLUSIVE_DOC_TYPES,
    AuditAction,
    DocStatus,
    MatchMethod,
)
from propdocs_core.models import Alias, Assignment, AuditLog, Document, MatchCandidate, MatchModel, Property
from propdocs_core.publish import refresh_publication
from propdocs_engine.master_list import GENERATED_PIN_PREFIX
from propdocs_engine.matching.fellegi_sunter import FellegiSunterModel
from propdocs_engine.matching.probabilistic import ProbabilisticScorer
from propdocs_engine.matching.router import RouteDecision, policy_version, route
from propdocs_engine.matching.scorer import Candidate, DocumentInput, PropertyRef, Scorer
from propdocs_engine.pdf.extractor import ERROR_NO_TEXT_LAYER
from propdocs_engine.pdf.signals import commencement_date, is_amendment
from propdocs_engine.pipeline.ingest import BATCH_SIZE, Progress

LOG = logging.getLogger(__name__)
DUPLICATE_SCORE = 0.97
# Second pass re-scores everything still undecided, so new aliases and verified duplicates clear the queue.
OPEN_STATUSES = (DocStatus.EXTRACTED, DocStatus.NEEDS_REVIEW, DocStatus.REJECTED)
# Where a document went this time, as the run history counts it.
OUTCOME_COUNT = {DocStatus.AUTO_ACCEPTED: "filed", DocStatus.NEEDS_REVIEW: "for_people",
                 DocStatus.REJECTED: "no_match"}
ROUTE_AUDIT = {
    DocStatus.AUTO_ACCEPTED: AuditAction.AUTO_ACCEPT,
    DocStatus.NEEDS_REVIEW: AuditAction.ROUTE_REVIEW,
    DocStatus.REJECTED: AuditAction.ROUTE_REJECT,
}


def build_rule_scorer(session: Session) -> Scorer:
    """The rule scorer over the current catalogue and alias memory. Also the blocking stage for every scorer."""
    props = [
        PropertyRef(p.id, p.property_code, p.street_number, p.street_name, p.zipcode,
                    "" if p.pin.startswith(GENERATED_PIN_PREFIX) else p.pin)
        for p in session.scalars(select(Property))
    ]
    aliases = {(a.alias_text, a.doc_type): a.property_id for a in session.scalars(select(Alias))}
    return Scorer(props, aliases)


def build_scorer(session: Session) -> Scorer | ProbabilisticScorer:
    """The one live scorer: the active registry model if there is one, else the rules."""
    base = build_rule_scorer(session)
    active = session.scalar(select(MatchModel).where(MatchModel.is_active.is_(True)))
    if active is None:
        return base
    threshold = (active.metrics or {}).get("challenger", {}).get("recommended_threshold")
    return ProbabilisticScorer(base, FellegiSunterModel.from_json(active.params), threshold)


def verified_by_content(session: Session) -> dict[str, int]:
    """sha256 -> property for every human-verified document: byte-identical copies inherit the decision."""
    rows = session.execute(
        select(Document.sha256, Assignment.property_id)
        .join(Assignment, Assignment.document_id == Document.id)
        .where(Assignment.is_human_verified.is_(True), Document.status == DocStatus.APPROVED)
    ).all()
    decided: dict[str, set[int]] = {}
    for sha256, property_id in rows:
        decided.setdefault(sha256, set()).add(property_id)
    # A copy of a document that covers several properties needs a person again: a machine files under one.
    return {sha256: next(iter(ids)) for sha256, ids in decided.items() if len(ids) == 1}


def _inherit_verified(candidates: list[Candidate], property_id: int) -> list[Candidate]:
    inherited = Candidate(property_id, DUPLICATE_SCORE, "DUPLICATE_OF_VERIFIED(sha256)", {"duplicate": True})
    return [inherited, *[c for c in candidates if c.property_id != property_id]][: SETTINGS.TOP_K_CANDIDATES]


def hard_to_read(doc: Document) -> str | None:
    """Why the text itself is not good enough to act on without a person, or None."""
    if doc.error_code == ERROR_NO_TEXT_LAYER:
        return "scan with no readable text: only the file name points here"
    if doc.ocr_confidence is not None and doc.ocr_confidence < SETTINGS.OCR_MIN_CONFIDENCE:
        return f"scan was hard to read ({doc.ocr_confidence:.0f}% confidence)"
    return None


def _store_candidates(session: Session, doc: Document, scorer: Scorer | ProbabilisticScorer,
                      verified: dict[str, int], policy: str) -> None:
    previous_status = doc.status
    doc_input = DocumentInput(doc.file_name, doc.folder, doc.text_excerpt, doc.doc_type)
    candidates = scorer.score(doc_input, SETTINGS.TOP_K_CANDIDATES)
    if doc.sha256 in verified:
        candidates = _inherit_verified(candidates, verified[doc.sha256])
    session.execute(delete(MatchCandidate).where(MatchCandidate.document_id == doc.id))
    for rank, cand in enumerate(candidates, start=1):
        session.add(MatchCandidate(document_id=doc.id, property_id=cand.property_id, rank=rank,
                                   score=cand.score, reason=cand.reason, features=cand.features))
    decision = route(candidates, scorer.auto_threshold)
    if decision.status == DocStatus.AUTO_ACCEPTED and (doubt := hard_to_read(doc)):
        decision = RouteDecision(DocStatus.NEEDS_REVIEW, doubt)
    top = candidates[0] if candidates else None
    doc.top_score = top.score if top else None
    if previous_status == decision.status and previous_status != DocStatus.EXTRACTED:
        return  # second pass changed nothing: keep the audit log quiet
    doc.status = decision.status
    session.execute(delete(Assignment).where(Assignment.document_id == doc.id))
    if decision.status == DocStatus.AUTO_ACCEPTED and top:
        session.add(Assignment(document_id=doc.id, property_id=top.property_id, method=MatchMethod.AUTO,
                               score=top.score))
        spot_checks.pick(session, doc, top.property_id, scorer.version, top.score)
    session.add(AuditLog(document_id=doc.id, action=ROUTE_AUDIT[decision.status], actor=ENGINE_ACTOR,
                         method=MatchMethod.AUTO, from_status=previous_status, to_status=decision.status,
                         to_property_id=top.property_id if top else None, score=top.score if top else None,
                         note=decision.note, model_version=scorer.version, policy_version=policy))


def _resolve_succession(session: Session, members: list[tuple[Document, Assignment]]) -> bool:
    """A newer lease that explicitly supersedes the older one is succession, not conflict.
    Requires every member to carry a distinct commencement date and the newest to declare itself
    an amendment/successor; otherwise a human decides."""
    dated = [(commencement_date(d.text_excerpt), d, a) for d, a in members]
    dates = [dt for dt, _, _ in dated]
    if None in dates or len(set(dates)) != len(dates):
        return False
    dated.sort(key=lambda item: item[0], reverse=True)
    _, newest, _ = dated[0]
    if not is_amendment(newest.text_excerpt):
        return False
    for _, doc, assignment in dated[1:]:
        assignment.superseded_by_document_id = newest.id
        session.add(AuditLog(document_id=doc.id, action=AuditAction.SUPERSEDE, actor=ENGINE_ACTOR,
                             method=MatchMethod.AUTO, from_status=doc.status, to_status=DocStatus.SUPERSEDED,
                             to_property_id=assignment.property_id,
                             note=f"successor document {newest.id} has a later commencement date"))
        doc.status = DocStatus.SUPERSEDED
    return True


def flag_conflicts(session: Session) -> int:
    """Two accepted docs of an exclusive type on one property: neither is trusted until a human picks."""
    crowded = session.execute(
        select(Assignment.property_id, Document.doc_type)
        .join(Document, Document.id == Assignment.document_id)
        .where(Document.status.in_(ACCEPTED_STATUSES), Document.doc_type.in_(EXCLUSIVE_DOC_TYPES))
        .group_by(Assignment.property_id, Document.doc_type).having(func.count() > 1)
    ).all()
    flagged = 0
    for property_id, doc_type in crowded:
        members = session.execute(
            select(Document, Assignment).join(Assignment, Assignment.document_id == Document.id)
            .where(Assignment.property_id == property_id, Document.doc_type == doc_type,
                   Document.status.in_(ACCEPTED_STATUSES))
        ).all()
        if any(d.status == DocStatus.APPROVED for d, _ in members) or _resolve_succession(session, members):
            continue
        for doc, assignment in members:
            session.delete(assignment)
            session.add(AuditLog(document_id=doc.id, action=AuditAction.FLAG_CONFLICT, actor=ENGINE_ACTOR,
                                 method=MatchMethod.AUTO, from_status=doc.status, to_status=DocStatus.CONFLICT,
                                 to_property_id=property_id, note=f"{len(members)} {doc_type} docs for one property"))
            doc.status = DocStatus.CONFLICT
            flagged += 1
    session.commit()
    return flagged


@dataclass(frozen=True)
class Matcher:
    """Everything one run matches with, loaded once and shared by every part a worker does for that run."""

    scorer: Scorer | ProbabilisticScorer
    policy: str
    verified: dict[str, int]


_MATCHERS: dict[int, Matcher] = {}  # job id -> matcher; only the current job's is kept


def load_matcher(session: Session, job_id: int | None = None) -> Matcher:
    """Build the live matcher, or reuse the one already built for this job."""
    if job_id is not None and job_id in _MATCHERS:
        return _MATCHERS[job_id]
    scorer = build_scorer(session)
    matcher = Matcher(scorer, policy_version(scorer.auto_threshold), verified_by_content(session))
    if job_id is not None:
        _MATCHERS.clear()
        _MATCHERS[job_id] = matcher
    return matcher


def open_document_ids(session: Session, open_queue: bool) -> Sequence[int]:
    """EXTRACTED documents; with ``open_queue`` also the undecided ones, for a second pass."""
    statuses = OPEN_STATUSES if open_queue else (DocStatus.EXTRACTED,)
    return session.scalars(select(Document.id).where(Document.status.in_(statuses)).order_by(Document.id)).all()


def resolve_batch(session: Session, ids: Sequence[int], job_id: int | None = None,
                  _options: dict | None = None) -> dict[str, int]:
    """Match these documents and store the decisions. Returns counts; the caller commits.

    A document decided by a person since the job was planned is left alone."""
    matcher = load_matcher(session, job_id)
    counts = {"resolved": 0, "cleared_from_queue": 0, "filed": 0, "for_people": 0, "no_match": 0}
    for start in range(0, len(ids), BATCH_SIZE):
        chunk = ids[start:start + BATCH_SIZE]
        for doc in session.scalars(select(Document).where(Document.id.in_(chunk), Document.status.in_(OPEN_STATUSES))):
            before = doc.status
            _store_candidates(session, doc, matcher.scorer, matcher.verified, matcher.policy)
            counts["resolved"] += 1
            counts["cleared_from_queue"] += (before == DocStatus.NEEDS_REVIEW
                                             and doc.status == DocStatus.AUTO_ACCEPTED)
            if doc.status != before and doc.status in OUTCOME_COUNT:
                counts[OUTCOME_COUNT[doc.status]] += 1
        session.flush()
    return counts


def finish_resolve(session: Session) -> int:
    """The steps that need every decision in place: conflicts between documents, then publication."""
    flagged = flag_conflicts(session)
    refresh_publication(session)
    return flagged


def resolve_pending(session: Session, progress: Progress | None = None, open_queue: bool = False) -> dict:
    """Match everything waiting, in this process. The worker uses parts instead (``propdocs_engine.parts``)."""
    ids = open_document_ids(session, open_queue)
    counts = resolve_batch(session, ids)
    session.commit()
    if progress:
        progress(len(ids), len(ids))
    counts["conflicts"] = finish_resolve(session)
    LOG.info("resolved %(resolved)s documents, %(conflicts)s conflicts, %(cleared_from_queue)s cleared", counts)
    return counts
