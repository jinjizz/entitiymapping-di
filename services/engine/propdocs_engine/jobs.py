"""Execute one queued job: the pipeline stages it names, with live progress on the JOBS row."""

import logging
from datetime import UTC, datetime

from propdocs_core import runtime
from propdocs_core.constants import JobKind, JobStatus
from propdocs_core.db import session_scope
from propdocs_core.models import Job
from propdocs_core.search import request_reindex
from propdocs_engine.catalog import publish_catalog
from propdocs_engine.parts import Progress, run_in_parts
from propdocs_engine.pipeline.ingest import new_document_ids, sync_sources
from propdocs_engine.pipeline.quality import run_checks
from propdocs_engine.pipeline.resolve import build_rule_scorer, finish_resolve, open_document_ids
from propdocs_engine.pipeline.train import train_and_maybe_promote

TRAIN_ACTOR = "resolver-engine/train"


class QualityGateError(RuntimeError):
    """A blocking data-quality check failed; the job (and any orchestrator run) must fail loudly."""

LOG = logging.getLogger(__name__)


def _update(job_id: int, **fields: object) -> None:
    with session_scope() as session:
        job = session.get(Job, job_id)
        for key, value in fields.items():
            setattr(job, key, value)


def _match(job_id: int, worker_id: str, progress: Progress, open_queue: bool) -> dict:
    """Match in parts, then settle what needs every decision in place."""
    with session_scope() as session:
        ids = open_document_ids(session, open_queue)
    counts = run_in_parts(job_id, worker_id, "RESOLVE", ids, progress=progress)
    with session_scope() as session:
        counts["conflicts"] = finish_resolve(session)
    return counts


def run_job(job_id: int, kind: JobKind, worker_id: str = "in-process") -> None:
    """Run a job to completion and record the outcome. Never raises: failures are stored on the job.

    Args:
        job_id: The JOBS row to report progress and results on (already claimed as RUNNING).
        worker_id: Who is running it; other workers may help with its parts.
        kind: INGEST (sync + extract), RESOLVE (second pass over the open queue), PIPELINE (both),
            TRAIN (fit a model, promote it if better, re-score the open queue) or QUALITY (checks).
    """
    _update(job_id, status=JobStatus.RUNNING, worker_id=worker_id)
    with session_scope() as session:
        runtime.apply(session, force=True)  # thresholds edited in the console apply from this job on

    def progress(done: int, total: int) -> None:
        _update(job_id, done=done, total=total)

    try:
        result: dict | None = None
        with session_scope() as session:
            errors, message = 0, []
            if kind in (JobKind.INGEST, JobKind.PIPELINE):
                seen = sync_sources(session)
                counts = run_in_parts(job_id, worker_id, "EXTRACT", new_document_ids(session), progress=progress)
                errors = counts["errors"]
                message.append(f"synced {seen}, extracted {counts['processed']}, errors {errors}")
                if counts["unavailable"]:
                    message.append(f"{counts['unavailable']} files not available, will retry")
            if kind in (JobKind.RESOLVE, JobKind.PIPELINE):
                outcome = _match(job_id, worker_id, progress, open_queue=kind == JobKind.RESOLVE)
                message.append(f"resolved {outcome['resolved']}, cleared {outcome['cleared_from_queue']} from queue")
            if kind == JobKind.TRAIN:
                result = train_and_maybe_promote(session, build_rule_scorer(session), TRAIN_ACTOR)
                verdict = "promoted" if result["promoted"] else "kept the live matcher"
                message.append(f"trained {result['version']}, {verdict}")
                if result["promoted"]:
                    outcome = _match(job_id, worker_id, progress, open_queue=True)
                    message.append(f"re-scored open queue, cleared {outcome['cleared_from_queue']}")
            if kind == JobKind.CATALOG:
                result = publish_catalog(session)
                message.append(f"{result['proposals']} metadata proposals: " + (result.get("skipped") or "published"))
            if kind == JobKind.QUALITY:
                result = run_checks(session)
                message.append(f"{len(result['checks'])} checks, {len(result['warnings'])} warnings")
                if not result["passed"]:
                    _update(job_id, result=result)
                    raise QualityGateError("blocking checks failed: " + ", ".join(result["failed_blocking"]))
        request_reindex()  # publication may have changed; the search projection follows the database
        _update(job_id, status=JobStatus.SUCCEEDED, lease_until=None, errors=errors, message="; ".join(message),
                result=result, finished_at=datetime.now(UTC))
        LOG.info("job %s (%s) succeeded: %s", job_id, kind, "; ".join(message))
    except Exception as exc:
        LOG.exception("job %s (%s) failed", job_id, kind)
        _update(job_id, status=JobStatus.FAILED, lease_until=None, message=str(exc)[:400],
                finished_at=datetime.now(UTC))
