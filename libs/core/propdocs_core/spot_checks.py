"""Measuring automatic filing on real documents: pick some at random, let a person confirm, count.

Shared by the engine (which picks) and the API (which records what people decided and reports the result)."""

import zlib
from datetime import UTC, datetime

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.constants import DocStatus
from propdocs_core.evaluation import precision_lower_bound
from propdocs_core.models import Assignment, Document, SpotCheck

_BUCKETS = 1_000_000


def is_picked(document_id: int, sha256: str) -> bool:
    """Whether this filing is in the sample. Decided by a hash, so running a job twice picks the same documents
    and nobody can steer which ones are looked at."""
    return zlib.crc32(f"spot-check:{document_id}:{sha256}".encode()) % _BUCKETS < SETTINGS.SPOT_CHECK_RATE * _BUCKETS


def pick(session: Session, doc: Document, property_id: int, model_version: str, score: float) -> None:
    """Add an automatic filing to the sample when the hash says so. A document is checked at most once."""
    if is_picked(doc.id, doc.sha256) and \
            session.scalar(select(SpotCheck.id).where(SpotCheck.document_id == doc.id)) is None:
        session.add(SpotCheck(document_id=doc.id, property_id=property_id, model_version=model_version, score=score))


def record(session: Session, document_id: int, decided: set[int], actor: str) -> None:
    """A person decided about a document. If it was waiting for a spot check, that decision is the answer."""
    waiting = session.scalar(select(SpotCheck).where(SpotCheck.document_id == document_id,
                                                     SpotCheck.was_right.is_(None)))
    if waiting is not None:
        waiting.was_right = decided == {waiting.property_id}
        waiting.checked_by, waiting.checked_at = actor, datetime.now(UTC)


def waiting_ids():  # noqa: ANN201  (SQLAlchemy select)
    """Documents filed automatically, picked, still filed that way and not yet looked at."""
    return (select(SpotCheck.document_id).join(Document, Document.id == SpotCheck.document_id)
            .join(Assignment, Assignment.document_id == Document.id)
            .where(SpotCheck.was_right.is_(None), Document.status == DocStatus.AUTO_ACCEPTED))


def summary(session: Session) -> dict:
    """The measured accuracy of automatic filing: overall and per matcher version, with what the sample proves."""
    right = func.sum(case((SpotCheck.was_right.is_(True), 1), else_=0))
    rows = session.execute(
        select(SpotCheck.model_version, func.count(), right, func.max(SpotCheck.checked_at))
        .where(SpotCheck.was_right.is_not(None)).group_by(SpotCheck.model_version)
        .order_by(func.max(SpotCheck.checked_at).desc())).all()

    def line(checked: int, good: int) -> dict:
        return {"checked": checked, "right": good, "accuracy": round(good / checked, 4) if checked else None,
                "accuracy_at_least": precision_lower_bound(good, checked) if checked else None}

    waiting = session.scalar(select(func.count()).select_from(waiting_ids().distinct().subquery())) or 0
    return {"rate": SETTINGS.SPOT_CHECK_RATE, "waiting": waiting,
            **line(sum(r[1] for r in rows), sum(int(r[2]) for r in rows)),
            "by_matcher": [{"version": version, **line(n, int(good))} for version, n, good, _ in rows]}
