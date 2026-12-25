"""Health for load balancers and orchestrators, and metrics for Prometheus.

*Live* asks only whether the process answers: restarting it would not bring the database back. *Ready* asks whether
this replica can do its work, so a load balancer leaves it out while it cannot. The website's and the console's nginx
do not forward ``/metrics``; it is for the inside of the network.
"""

import time
from collections.abc import Iterator
from datetime import UTC, datetime

from fastapi import APIRouter, Response
from prometheus_client.core import GaugeMetricFamily
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError

from propdocs_api.services.metrics import published_without_approval
from propdocs_core import cache, observability
from propdocs_core.config import SETTINGS
from propdocs_core.constants import DocStatus, JobStatus
from propdocs_core.db import SESSION_FACTORY
from propdocs_core.models import Document, EngineHeartbeat, Job, JobPart, Source

ROUTER = APIRouter(tags=["health"])


@ROUTER.get("/api/health")
@ROUTER.get("/api/health/live")
def live() -> dict:
    """The process answers."""
    return {"status": "ok"}


@ROUTER.get("/api/health/ready")
def ready(response: Response) -> dict:
    """This replica can serve. The cache is reported but not required: without it answers are slower, still right."""
    try:
        with SESSION_FACTORY() as session:
            session.execute(text("SELECT 1"))
        database = True
    except SQLAlchemyError:
        database, response.status_code = False, 503
    return {"status": "ok" if database else "unavailable", "database": database, "cache": cache.status()["healthy"]}


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


class PlatformState:
    """Figures an alert or an autoscaler needs, read from the database when Prometheus asks."""

    def collect(self) -> Iterator[GaugeMetricFamily]:
        """One gauge per figure. When the database is away only ``propdocs_database_up`` is reported."""
        started, now = time.perf_counter(), datetime.now(UTC)
        try:
            with SESSION_FACTORY() as session:
                queued, running, oldest = session.execute(select(
                    func.count().filter(Job.status == JobStatus.QUEUED),
                    func.count().filter(Job.status == JobStatus.RUNNING),
                    func.min(Job.created_at).filter(Job.status == JobStatus.QUEUED))).one()
                parts = session.scalar(select(func.count()).select_from(JobPart).where(
                    JobPart.status.in_((JobStatus.QUEUED, JobStatus.RUNNING)))) or 0
                waiting = session.scalar(select(func.count()).select_from(Document).where(
                    Document.status.in_((DocStatus.NEEDS_REVIEW, DocStatus.CONFLICT)))) or 0
                seen = [_aware(s) for s in session.scalars(select(EngineHeartbeat.last_seen_at))]
                synced = session.execute(select(Source.name, Source.last_synced_at)).all()
                broken = published_without_approval(session)
        except SQLAlchemyError:
            yield GaugeMetricFamily("propdocs_database_up", "Whether the database answers.", 0)
            return
        alive = sum((now - s).total_seconds() < SETTINGS.ENGINE_HEARTBEAT_STALE_SECONDS for s in seen)
        for name, text_, value in (
            ("propdocs_database_up", "Whether the database answers.", 1),
            ("propdocs_database_seconds", "Time the figures on this page took.", time.perf_counter() - started),
            ("propdocs_jobs_queued", "Jobs waiting for a worker.", queued),
            ("propdocs_jobs_running", "Jobs being worked on.", running),
            # The autoscaler's figure: how many workers would have something to do right now.
            ("propdocs_engine_work", "Pieces of work waiting or being done.", queued + max(parts, running)),
            ("propdocs_oldest_queued_seconds", "How long the first job in line has waited.",
             (now - _aware(oldest)).total_seconds() if oldest else 0),
            ("propdocs_engine_workers", "Engine workers heard from in time.", alive),
            ("propdocs_review_waiting", "Documents waiting for a person.", waiting),
            ("propdocs_published_without_approval", "Public documents nobody approved. Must be 0.", broken),
            ("propdocs_cache_up", "Whether the shared cache answers (1 when none is configured).",
             int(cache.status()["healthy"])),
        ):
            yield GaugeMetricFamily(name, text_, value)
        ages = GaugeMetricFamily("propdocs_source_age_seconds", "Time since a source was last read.",
                                 labels=["source"])
        for name, last in synced:
            if last:
                ages.add_metric([name], (now - _aware(last)).total_seconds())
        yield ages


@ROUTER.get("/metrics", include_in_schema=False)
def metrics_page() -> Response:
    """Prometheus metrics of this process, plus the state of the platform."""
    body, content_type = observability.render(PlatformState())
    return Response(body, headers={"Content-Type": content_type})
