"""Admin operations: dashboard, config, jobs, audit trail, sources, property coverage, system health."""

from datetime import UTC, datetime

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from propdocs_api.identity.roles import area_guard
from propdocs_api.schemas.common import Page, PageParams
from propdocs_api.schemas.dto import AuditOut, JobOut, PropertyOut
from propdocs_api.services import evaluation, executive, metrics
from propdocs_api.services.queries import paginate
from propdocs_core import search as search_client
from propdocs_core.config import SETTINGS
from propdocs_core.constants import ACCEPTED_STATUSES, DocStatus, JobKind
from propdocs_core.db import ENGINE, get_session
from propdocs_core.jobs import enqueue_job
from propdocs_core.models import Assignment, AuditLog, Document, EngineHeartbeat, Job, MatchCandidate, Property, Source
from propdocs_core.publish import published_counts
from propdocs_core.storage import get_object_store

ROUTER = APIRouter(prefix="/api/admin", tags=["admin-ops"])
# The activity log and system status are the administrator's; the other teams see their own work only.
ADMIN_ONLY = area_guard("platform")


@ROUTER.get("/metrics")
def get_metrics(session: Session = Depends(get_session)) -> dict:
    return metrics.dashboard(session)


@ROUTER.get("/overview")
def get_overview(session: Session = Depends(get_session)) -> dict:
    """The Overview's KPIs: website coverage, automation, risk, and a fortnight of decisions."""
    return executive.overview(session, metrics.dashboard(session))


@ROUTER.get("/evaluation")
def get_evaluation(session: Session = Depends(get_session)) -> dict:
    return evaluation.evaluate(session)


@ROUTER.get("/settings")
def get_settings() -> dict:
    return metrics.settings_view()


@ROUTER.get("/sources")
def get_sources(session: Session = Depends(get_session)) -> list[dict]:
    counts: dict[int, dict[str, int]] = {}
    for source_id, status, n in session.execute(
        select(Document.source_id, Document.status, func.count()).group_by(Document.source_id, Document.status)
    ):
        counts.setdefault(source_id, {})[status] = n
    out = []
    for s in session.scalars(select(Source).order_by(Source.id)):
        by_status = counts.get(s.id, {})
        out.append({
            "id": s.id, "name": s.name, "kind": s.kind, "root": s.root, "last_synced_at": s.last_synced_at,
            "documents": sum(by_status.values()), "by_status": by_status,
            "errors": by_status.get(DocStatus.ERROR, 0),
            "pending_review": by_status.get(DocStatus.NEEDS_REVIEW, 0) + by_status.get(DocStatus.CONFLICT, 0),
        })
    return out


@ROUTER.get("/properties/search", response_model=list[PropertyOut])
def search_properties(q: str, limit: int = 15, session: Session = Depends(get_session)) -> list[PropertyOut]:
    like = f"%{q}%"
    stmt = select(Property).where(or_(
        Property.property_code.ilike(like), Property.street_name.ilike(like), Property.city.ilike(like),
        Property.zipcode.ilike(like), Property.pin.ilike(like),
        (Property.street_number + " " + Property.street_name).ilike(like),
    )).limit(min(limit, 50))
    return [PropertyOut.model_validate(p) for p in session.scalars(stmt)]


@ROUTER.get("/properties/coverage")
def property_coverage(
    q: str | None = None, gaps_only: bool = False, params: PageParams = Depends(),
    session: Session = Depends(get_session),
) -> dict:
    """Per property: public documents live, all accepted documents, and documents waiting in review."""
    published = published_counts()
    accepted = (select(Assignment.property_id, func.count().label("n"))
                .join(Document, Document.id == Assignment.document_id)
                .where(Document.status.in_(ACCEPTED_STATUSES)).group_by(Assignment.property_id).subquery())
    pending = (select(MatchCandidate.property_id, func.count().label("n"))
               .join(Document, Document.id == MatchCandidate.document_id)
               .where(MatchCandidate.rank == 1, Document.status.in_((DocStatus.NEEDS_REVIEW, DocStatus.CONFLICT)))
               .group_by(MatchCandidate.property_id).subquery())
    n_pub, n_acc, n_pen = (func.coalesce(published.c.n, 0), func.coalesce(accepted.c.n, 0),
                           func.coalesce(pending.c.n, 0))
    stmt = (select(Property, n_pub, n_acc, n_pen)
            .outerjoin(published, published.c.property_id == Property.id)
            .outerjoin(accepted, accepted.c.property_id == Property.id)
            .outerjoin(pending, pending.c.property_id == Property.id))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Property.property_code.ilike(like), Property.street_name.ilike(like),
                              Property.city.ilike(like), Property.pin.ilike(like)))
    if gaps_only:
        stmt = stmt.where(n_pub == 0)
    rows, total = paginate(session, stmt.order_by(n_pen.desc(), n_pub.asc(), Property.id), params)
    return {
        "items": [{"property": PropertyOut.model_validate(p).model_dump(), "published_documents": a,
                   "accepted_documents": b, "pending_review": c} for p, a, b, c in rows],
        "total": total, "page": params.page, "page_size": params.page_size,
    }


@ROUTER.get("/audit", response_model=Page[AuditOut], dependencies=[Depends(ADMIN_ONLY)])
def list_audit(
    method: str | None = None, actor: str | None = None, document_id: int | None = None,
    params: PageParams = Depends(), session: Session = Depends(get_session),
) -> Page[AuditOut]:
    stmt = select(AuditLog).order_by(AuditLog.id.desc())
    if method:
        stmt = stmt.where(AuditLog.method == method)
    if actor:
        stmt = stmt.where(AuditLog.actor.ilike(f"%{actor}%"))
    if document_id:
        stmt = stmt.where(AuditLog.document_id == document_id)
    rows, total = paginate(session, stmt, params)
    return Page(items=[AuditOut.model_validate(r[0]) for r in rows], total=total,
                page=params.page, page_size=params.page_size)


@ROUTER.get("/jobs", response_model=Page[JobOut])
def list_jobs(kind: str | None = None, status: str | None = None, params: PageParams = Depends(),
              session: Session = Depends(get_session)) -> Page[JobOut]:
    """Runs, newest first, one page at a time; optionally one kind or one status."""
    stmt = select(Job).order_by(Job.id.desc())
    if kind:
        stmt = stmt.where(Job.kind == kind)
    if status:
        stmt = stmt.where(Job.status == status)
    rows, total = paginate(session, stmt, params)
    return Page(items=[JobOut.model_validate(r[0]) for r in rows], total=total,
                page=params.page, page_size=params.page_size)


@ROUTER.post("/jobs/{kind}", response_model=JobOut)
def start_job(kind: str, session: Session = Depends(get_session)) -> JobOut:
    """Queue a job on the shared queue. The engine service claims and runs it; the API never does."""
    try:
        job_kind = JobKind(kind.upper())
    except ValueError as exc:
        raise HTTPException(400, f"unknown job kind {kind}") from exc
    job_id = enqueue_job(job_kind)
    return JobOut.model_validate(session.get(Job, job_id))


def _storage_health() -> dict:
    store = get_object_store()
    return store.health() if store else {"kind": "none", "ok": True, "location": "read from the sources"}


def _orchestrator_health() -> dict:
    """Who schedules the pipeline, and when it is Airflow, whether its scheduler is alive."""
    if SETTINGS.SCHEDULER != "airflow" or not SETTINGS.AIRFLOW_URL:
        return {"scheduler": SETTINGS.SCHEDULER, "healthy": True, "detail": "engine schedules its own syncs"}
    try:
        body = httpx.get(f"{SETTINGS.AIRFLOW_URL}/api/v2/monitor/health", timeout=3).json()
        healthy = body.get("scheduler", {}).get("status") == "healthy"
        return {"scheduler": "airflow", "healthy": healthy, "detail": "scheduler healthy" if healthy
                else "scheduler not healthy"}
    except (httpx.HTTPError, ValueError) as exc:
        return {"scheduler": "airflow", "healthy": False, "detail": str(exc)[:200]}


@ROUTER.get("/system", dependencies=[Depends(ADMIN_ONLY)])
def system_status(session: Session = Depends(get_session)) -> dict:
    """Health of every moving part, for the console's status page and the top-bar indicator."""
    now = datetime.now(UTC)
    try:
        session.execute(text("SELECT 1"))
        database = {"healthy": True, "dialect": ENGINE.dialect.name}
    except Exception as exc:  # noqa: BLE001
        database = {"healthy": False, "dialect": ENGINE.dialect.name, "detail": str(exc)[:200]}
    workers = []
    for hb in session.scalars(select(EngineHeartbeat).order_by(EngineHeartbeat.last_seen_at.desc()).limit(10)):
        seen = hb.last_seen_at if hb.last_seen_at.tzinfo else hb.last_seen_at.replace(tzinfo=UTC)
        age = (now - seen).total_seconds()
        workers.append({"worker_id": hb.worker_id, "hostname": hb.hostname, "last_seen_seconds": round(age, 1),
                        "alive": age < SETTINGS.ENGINE_HEARTBEAT_STALE_SECONDS,
                        "current_job_id": hb.current_job_id, "jobs_completed": hb.jobs_completed})
    queued = session.scalar(select(func.count()).where(Job.status == "QUEUED")) or 0
    engine_healthy = any(w["alive"] for w in workers)
    return {
        "api": {"healthy": True, "version": "1.0.0"},
        "database": database,
        "engine": {"mode": "WORKER", "healthy": engine_healthy, "workers": workers, "queued_jobs": queued,
                   "sync_interval_seconds": SETTINGS.SYNC_INTERVAL_SECONDS},
        "search": search_client.health(),
        "storage": _storage_health(),
        "orchestrator": _orchestrator_health(),
        "checked_at": now,
    }
