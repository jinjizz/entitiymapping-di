"""Stage 5 (CHECK): data-quality checks over the corpus, the decisions and the publication rule.

Each check returns a plain-language result. ``BLOCKING`` checks guard an invariant (nothing reaches the public
site without a calibrated match or a human approval): a failure fails the job, and so the orchestrator's run.
``WARNING`` checks flag drift worth a look (unreadable files piling up, a growing review queue, a source that
stopped syncing) without stopping the pipeline.
"""

import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from propdocs_core import spot_checks
from propdocs_core.config import SETTINGS
from propdocs_core.constants import ACCEPTED_STATUSES, PUBLIC_DOC_TYPES, DocStatus
from propdocs_core.models import Assignment, Connection, Document, Source
from propdocs_core.storage import get_object_store

BLOCKING, WARNING = "BLOCKING", "WARNING"
MAX_UNREADABLE_SHARE = 0.10
MIN_SPOT_CHECKS, MIN_SPOT_CHECK_ACCURACY = 20, 0.98
MAX_REVIEW_SHARE = 0.35
MIN_ARCHIVED_SHARE = 0.99
ARCHIVE_SAMPLE = 200  # sample, so the check stays cheap at millions of documents
STALE_SYNC_FACTOR = 3  # a source is stale after three missed sync intervals


def _check(key: str, title: str, severity: str, passed: bool, detail: str, value: float | int | None = None) -> dict:
    return {"key": key, "title": title, "severity": severity, "passed": passed, "detail": detail, "value": value}


def _count(session: Session, stmt) -> int:  # noqa: ANN001
    return session.scalar(select(func.count()).select_from(stmt.subquery())) or 0


def publication_rule(session: Session) -> dict:
    """Every published document is accepted (calibrated or human-approved), public-typed and current."""
    bad = _count(session, select(Assignment.id).join(Document, Document.id == Assignment.document_id).where(
        Assignment.is_published.is_(True),
        (Document.status.not_in(ACCEPTED_STATUSES)) | (Document.doc_type.not_in(PUBLIC_DOC_TYPES))
        | (Assignment.superseded_by_document_id.is_not(None)),
    ))
    return _check("publication_rule", "Only approved documents are public", BLOCKING, bad == 0,
                  "Every public document was matched with high confidence or approved by a person." if bad == 0
                  else f"{bad} public documents were neither confidently matched nor approved.", bad)


def single_owner(session: Session) -> dict:
    """Only a person may attach a document to several properties; a machine files under one or asks."""
    several = select(Assignment.document_id).group_by(Assignment.document_id).having(func.count() > 1)
    bad = _count(session, select(Assignment.id).where(Assignment.document_id.in_(several),
                                                      Assignment.is_human_verified.is_(False)))
    return _check("single_owner", "Only people attach a document to several properties", BLOCKING, bad == 0,
                  "Every document on more than one property was put there by a person." if bad == 0
                  else f"{bad} automatic filings share a document with another property.", bad)


def spot_check_accuracy(session: Session) -> dict:
    """The random sample of automatic filings: enough to notice when the matcher starts going wrong."""
    found = spot_checks.summary(session)
    checked, wrong = found["checked"], found["checked"] - found["right"]
    enough = checked >= MIN_SPOT_CHECKS
    passed = not enough or found["accuracy"] >= MIN_SPOT_CHECK_ACCURACY
    detail = (f"{checked} automatic filings double-checked, {wrong} wrong." if enough
              else f"{checked} automatic filings double-checked so far; {MIN_SPOT_CHECKS} are needed to judge.")
    return _check("spot_check_accuracy", "Automatic filing is accurate", WARNING, passed, detail, found["accuracy"])


def unreadable_share(session: Session, total: int) -> dict:
    errors = _count(session, select(Document.id).where(Document.status == DocStatus.ERROR))
    share = errors / total if total else 0.0
    return _check("unreadable_files", "Unreadable files", WARNING, share <= MAX_UNREADABLE_SHARE,
                  f"{errors} of {total} files could not be read ({share:.0%}); the limit is "
                  f"{MAX_UNREADABLE_SHARE:.0%}.", round(share, 4))


def review_share(session: Session, total: int) -> dict:
    waiting = _count(session, select(Document.id).where(Document.status.in_((DocStatus.NEEDS_REVIEW,
                                                                             DocStatus.CONFLICT))))
    share = waiting / total if total else 0.0
    return _check("review_queue", "Documents waiting for a person", WARNING, share <= MAX_REVIEW_SHARE,
                  f"{waiting} documents ({share:.0%}) wait for review; above {MAX_REVIEW_SHARE:.0%} the matcher "
                  "probably needs retraining.", waiting)


def archive_coverage(session: Session) -> dict:
    store = get_object_store()
    if store is None:
        return _check("archive_coverage", "Files kept in object storage", WARNING, True,
                      "Object storage is switched off; files are read from the sources.")
    shas = session.scalars(select(Document.sha256).where(Document.status.not_in((DocStatus.NEW,
                                                                                 DocStatus.SOURCE_REMOVED)))).all()
    sample = random.Random(SETTINGS.SEED).sample(shas, min(ARCHIVE_SAMPLE, len(shas))) if shas else []
    stored = sum(1 for sha in sample if store.exists(sha))
    share = stored / len(sample) if sample else 1.0
    return _check("archive_coverage", "Files kept in object storage", WARNING, share >= MIN_ARCHIVED_SHARE,
                  f"{stored} of {len(sample)} sampled files are in {store.kind} storage.", round(share, 4))


def source_freshness(session: Session) -> dict:
    interval = SETTINGS.SYNC_INTERVAL_SECONDS
    disabled = set(session.scalars(select(Connection.source_id).where(Connection.enabled.is_(False))))
    sources = [s for s in session.scalars(select(Source)) if s.id not in disabled]
    if interval <= 0:
        return _check("source_freshness", "Sources synced recently", WARNING, True,
                      "Scheduled sync is off; sources sync when a run is started.")
    limit = datetime.now(UTC) - timedelta(seconds=interval * STALE_SYNC_FACTOR)
    stale = [s.name for s in sources if s.last_synced_at is None or _aware(s.last_synced_at) < limit]
    return _check("source_freshness", "Sources synced recently", WARNING, not stale,
                  "Every connected source synced recently." if not stale
                  else f"Not synced recently: {', '.join(stale[:5])}.", len(stale))


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def run_checks(session: Session) -> dict:
    """Run every check. ``passed`` is False only when a BLOCKING check fails."""
    total = _count(session, select(Document.id).where(Document.status != DocStatus.SOURCE_REMOVED))
    checks = [publication_rule(session), single_owner(session), spot_check_accuracy(session),
              unreadable_share(session, total), review_share(session, total),
              archive_coverage(session), source_freshness(session)]
    blocking_failed = [c["key"] for c in checks if c["severity"] == BLOCKING and not c["passed"]]
    return {"passed": not blocking_failed, "failed_blocking": blocking_failed,
            "warnings": [c["key"] for c in checks if c["severity"] == WARNING and not c["passed"]],
            "documents": total, "checks": checks, "ran_at": datetime.now(UTC).isoformat()}
