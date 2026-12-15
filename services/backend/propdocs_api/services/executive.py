"""The Overview's KPIs: the handful of numbers a CEO or CTO asks about, all counted from what the system recorded.

Nothing here is estimated or modelled (no "hours saved"): every figure is a count or a ratio of counts, so it can
be traced back to rows in DOCUMENTS, ASSIGNMENTS, AUDIT_LOG and ENQUIRIES.
"""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from propdocs_core.constants import AuditAction, DocStatus, MatchMethod
from propdocs_core.models import AuditLog, Enquiry

TREND_DAYS = 14


def _ratio(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def _trend(session: Session) -> list[dict]:
    """Decisions per day for the last fortnight: filed by the engine vs decided by a person."""
    since = datetime.now(UTC) - timedelta(days=TREND_DAYS - 1)
    day = func.date(AuditLog.created_at)
    rows = session.execute(
        select(day, AuditLog.method, func.count())
        .where(AuditLog.created_at >= since.replace(hour=0, minute=0, second=0, microsecond=0),
               AuditLog.action.in_((AuditAction.AUTO_ACCEPT, AuditAction.HUMAN_APPROVE, AuditAction.HUMAN_CORRECT)))
        .group_by(day, AuditLog.method)
    ).all()
    counts: dict[str, dict[str, int]] = {}
    for when, method, n in rows:
        key = when.isoformat() if isinstance(when, date) else str(when)[:10]
        counts.setdefault(key, {})["auto" if method == MatchMethod.AUTO else "human"] = n
    today = datetime.now(UTC).date()
    days = [(today - timedelta(days=i)).isoformat() for i in range(TREND_DAYS - 1, -1, -1)]
    return [{"day": d, "auto": counts.get(d, {}).get("auto", 0), "human": counts.get(d, {}).get("human", 0)}
            for d in days]


def overview(session: Session, dashboard: dict) -> dict:
    """KPIs grouped the way the Overview shows them. ``dashboard`` is ``metrics.dashboard`` (already computed)."""
    by_status: dict[str, int] = dashboard["by_status"]
    total = dashboard["documents_total"]
    approved = session.scalar(select(func.count()).where(AuditLog.action == AuditAction.HUMAN_APPROVE)) or 0
    corrected = session.scalar(select(func.count()).where(AuditLog.action == AuditAction.HUMAN_CORRECT)) or 0
    week_ago = datetime.now(UTC) - timedelta(days=7)
    waiting = by_status.get(DocStatus.NEEDS_REVIEW, 0) + by_status.get(DocStatus.CONFLICT, 0)
    unreadable = by_status.get(DocStatus.ERROR, 0)
    return {
        "website": {
            "listed": dashboard["listed_properties"],
            "with_public_documents": dashboard["properties_with_public_docs"],
            "coverage": _ratio(dashboard["properties_with_public_docs"], dashboard["listed_properties"]),
            "published_documents": dashboard["published_documents"],
            "enquiries_new": session.scalar(select(func.count()).where(Enquiry.status == "NEW")) or 0,
            "enquiries_week": session.scalar(select(func.count()).where(Enquiry.created_at >= week_ago)) or 0,
        },
        "automation": {
            "documents": total,
            "filed_automatically": by_status.get(DocStatus.AUTO_ACCEPTED, 0),
            "rate": dashboard["auto_match_rate"],
            # How often a person disagreed with the system's first suggestion: the matcher's error rate in practice.
            "correction_rate": _ratio(corrected, approved + corrected),
            "people_decisions": approved + corrected,
        },
        "risk": {
            "published_without_approval": dashboard["published_without_approval"],
            "waiting_for_people": waiting,
            "oldest_wait_minutes": dashboard["review_queue_oldest_minutes"],
            "unreadable": unreadable,
            "unreadable_share": _ratio(unreadable, total),
        },
        "trend": _trend(session),
    }
