"""Is the platform healthy? The three numbers operations alerts on, plus document counts."""

from propdocs_api.services import metrics
from propdocs_core.db import SESSION_FACTORY

HEALTH_FIELDS = ("published_without_approval", "review_queue_oldest_minutes", "auto_match_rate", "documents_total",
                 "by_status", "published_documents", "human_decisions")


def platform_health() -> dict:
    """Publication invariant (published_without_approval must be 0), oldest review item in minutes, auto-match rate
    and document counts by status."""
    with SESSION_FACTORY() as session:
        dashboard = metrics.dashboard(session)
    return {field: dashboard[field] for field in HEALTH_FIELDS}
