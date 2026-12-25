"""Execute one queued job: the pipeline steps it names, with live progress on the JOBS row.

Each step returns the numbers people care about (files read, documents filed). The console turns them into
sentences, so nothing here writes prose for the screen.
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from propdocs_core import runtime
from propdocs_core.constants import JobKind, JobStatus
from propdocs_core.db import session_scope
from propdocs_core.models import Job, Run
from propdocs_core.observability import JOB_DURATION, JOBS
from propdocs_core.search import request_reindex
from propdocs_engine.catalog import publish_catalog
from propdocs_engine.parts import Progress, run_in_parts
from propdocs_engine.pipeline.ingest import follow_store, new_document_ids, sync_sources
from propdocs_engine.pipeline.quality import run_checks
from propdocs_engine.pipeline.resolve import build_rule_scorer, finish_resolve, open_document_ids
from propdocs_engine.pipeline.train import train_and_maybe_promote
from propdocs_engine.queue import HandedBackError

LOG = logging.getLogger(__name__)
TRAIN_ACTOR = "resolver-engine/train"
# What a PIPELINE job does, in order. The Airflow DAG queues the same steps one by one.
WHOLE_RUN = (JobKind.INGEST, JobKind.RESOLVE, JobKind.QUALITY, JobKind.CATALOG)


class QualityGateError(RuntimeError):
    """A blocking data-quality check failed; the job (and any orchestrator run) must fail loudly."""

    def __init__(self, result: dict) -> None:
        super().__init__("blocking checks failed: " + ", ".join(result["failed_blocking"]))
        self.result = result


@dataclass(frozen=True)
class Work:
    """What a step needs to know about the job it is part of."""

    job_id: int
    worker_id: str
    progress: Progress
    whole_run: bool


def _update(job_id: int, **fields: object) -> None:
    with session_scope() as session:
        job = session.get(Job, job_id)
        for key, value in fields.items():
            setattr(job, key, value)


def _match(work: Work, open_queue: bool) -> dict:
    """Match in parts, then settle what needs every decision in place."""
    with session_scope() as session:
        ids = open_document_ids(session, open_queue)
    counts = run_in_parts(work.job_id, work.worker_id, "RESOLVE", ids, progress=work.progress)
    with session_scope() as session:
        counts["conflicts"] = finish_resolve(session)
    return dict(counts)


def _ingest(work: Work) -> tuple[dict, str]:
    """Find new, changed and removed files in every source, then read them."""
    with session_scope() as session:
        follow_store(session)
        synced = sync_sources(session)
        ids = new_document_ids(session)
    counts = run_in_parts(work.job_id, work.worker_id, "EXTRACT", ids, progress=work.progress)
    result = {"seen": synced.seen, "read": counts["processed"], "unreadable": counts["errors"],
              "unavailable": counts["unavailable"], "failed_sources": synced.failed}
    return result, f"synced {synced.seen}, extracted {counts['processed']}, errors {counts['errors']}"


def _resolve(work: Work) -> tuple[dict, str]:
    """Match what was just read; on its own, also look again at everything still waiting for a person."""
    counts = _match(work, open_queue=not work.whole_run)
    return counts, f"resolved {counts.get('resolved', 0)}, cleared {counts.get('cleared_from_queue', 0)} from queue"


def _quality(_work: Work) -> tuple[dict, str]:
    """Check the publication rule and the data. A broken rule stops the run."""
    with session_scope() as session:
        result = run_checks(session)
    if not result["passed"]:
        raise QualityGateError(result)
    return result, f"{len(result['checks'])} checks, {len(result['warnings'])} warnings"


def _catalog(_work: Work) -> tuple[dict, str]:
    """Send datasets, schemas and lineage to the data catalogue."""
    with session_scope() as session:
        result = publish_catalog(session)
    return result, f"{result['proposals']} metadata proposals: " + (result.get("skipped") or "published")


def _train(work: Work) -> tuple[dict, str]:
    """Fit a matcher on reviewers' decisions. If it beats the live one, promote it and match the queue again."""
    with session_scope() as session:
        result = train_and_maybe_promote(session, build_rule_scorer(session), TRAIN_ACTOR)
    if not result["promoted"]:
        return result, f"trained {result['version']}, kept the live matcher"
    cleared = _match(work, open_queue=True).get("cleared_from_queue", 0)
    return {**result, "cleared_from_queue": cleared}, f"trained {result['version']}, promoted, cleared {cleared}"


STEPS: dict[JobKind, Callable[[Work], tuple[dict, str]]] = {
    JobKind.INGEST: _ingest, JobKind.RESOLVE: _resolve, JobKind.QUALITY: _quality, JobKind.CATALOG: _catalog,
    JobKind.TRAIN: _train,
}


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _whole_run(work: Work) -> tuple[dict, str]:
    """Every step in one job, each recorded as it goes so the console can show where the run is."""
    steps: list[dict] = []
    messages = []
    for kind in WHOLE_RUN:
        step = {"kind": kind, "status": JobStatus.RUNNING, "started_at": _now()}
        steps.append(step)
        _update(work.job_id, result={"steps": [dict(s) for s in steps]}, done=0, total=0)
        try:
            result, message = STEPS[kind](work)
        except HandedBackError:
            raise  # not a failure: the next worker does this step again
        except Exception as exc:
            step.update(status=JobStatus.FAILED, finished_at=_now(), message=str(exc)[:400],
                        result=getattr(exc, "result", None))
            _update(work.job_id, result={"steps": steps})
            raise
        step.update(status=JobStatus.SUCCEEDED, finished_at=_now(), result=result)
        messages.append(message)
    return {"steps": steps}, "; ".join(messages)


def _found_nothing(kind: JobKind, result: dict | None) -> bool:
    """Whether a finished job did nothing worth reading about. Most scheduled runs do nothing."""
    if kind == JobKind.PIPELINE:
        return all(_found_nothing(JobKind(s["kind"]), s.get("result")) for s in (result or {}).get("steps", []))
    if kind == JobKind.TRAIN:
        return False
    return not any((result or {}).get(key) for key in ("read", "unavailable", "failed_sources", "filed", "for_people",
                                                       "no_match", "warnings"))


def _note_on_run(job_id: int, quiet: bool) -> None:
    """A run is quiet only when every one of its jobs was."""
    with session_scope() as session:
        run_id = session.get(Job, job_id).run_id
        if run_id is not None and (run := session.get(Run, run_id)) is not None:
            run.quiet = quiet and run.quiet is not False


def run_job(job_id: int, kind: JobKind, worker_id: str = "in-process") -> None:
    """Run a job to completion and record the outcome. Failures are stored on the job, not raised.

    Raises only ``HandedBackError``, when this worker is being stopped and the rest is for another one.

    Args:
        job_id: The JOBS row to report progress and results on (already claimed as RUNNING).
        kind: One step (INGEST, RESOLVE, TRAIN, QUALITY, CATALOG), or PIPELINE for a whole run.
        worker_id: Who is running it; other workers may help with its parts.
    """
    _update(job_id, status=JobStatus.RUNNING, worker_id=worker_id)
    with session_scope() as session:
        runtime.apply(session, force=True)  # thresholds edited in the console apply from this job on

    def progress(done: int, total: int) -> None:
        _update(job_id, done=done, total=total)

    whole_run = kind == JobKind.PIPELINE
    work = Work(job_id, worker_id, progress, whole_run)
    outcome: dict[str, object]
    started = time.monotonic()
    try:
        result, message = _whole_run(work) if whole_run else STEPS[kind](work)
        outcome = {"status": JobStatus.SUCCEEDED, "message": message[:400], "result": result}
        if kind == JobKind.INGEST:
            outcome["errors"] = result["unreadable"]
        LOG.info("job %s (%s) succeeded: %s", job_id, kind, message)
    except HandedBackError:
        raise
    except Exception as exc:
        LOG.exception("job %s (%s) failed", job_id, kind)
        outcome = {"status": JobStatus.FAILED, "message": str(exc)[:400]}
        if isinstance(exc, QualityGateError) and not whole_run:
            outcome["result"] = exc.result
    JOBS.labels(kind, outcome["status"]).inc()
    JOB_DURATION.labels(kind).observe(time.monotonic() - started)
    _note_on_run(job_id, outcome["status"] == JobStatus.SUCCEEDED and _found_nothing(kind, outcome.get("result")))
    _update(job_id, lease_until=None, finished_at=datetime.now(UTC), **outcome)
    request_reindex()  # publication may have changed, also in a run that failed later; search follows the database
