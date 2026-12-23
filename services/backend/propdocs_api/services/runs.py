"""Runs as people read them: where each one is, what it did in a sentence, and what to do when it stopped.

Reads only our own tables. Airflow, when it is the scheduler, adds one thing: whether it is still going to do
something about a run that looks unfinished.
"""

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from propdocs_api.schemas.common import PageParams
from propdocs_core.constants import JobKind, JobStatus, Pipeline
from propdocs_core.models import Job, Run

DAGS = {Pipeline.DOCUMENTS: "propdocs_pipeline", Pipeline.LEARNING: "propdocs_learning"}
STEP_LABELS = {
    JobKind.INGEST: "Collect and read", JobKind.RESOLVE: "Match to properties", JobKind.QUALITY: "Safety checks",
    JobKind.CATALOG: "Update catalogue", JobKind.TRAIN: "Learn from decisions",
}
WHOLE = {
    Pipeline.DOCUMENTS: (JobKind.INGEST, JobKind.RESOLVE, JobKind.QUALITY, JobKind.CATALOG),
    Pipeline.LEARNING: (JobKind.TRAIN, JobKind.QUALITY),
}
SINGLE_LABELS = {JobKind.INGEST: "Collect only", JobKind.RESOLVE: "Match again", JobKind.QUALITY: "Safety checks",
                 JobKind.CATALOG: "Update catalogue", JobKind.TRAIN: "Retrain"}
# Between two steps an Airflow run has nothing going for a few seconds. Longer than this and it has stopped.
BETWEEN_STEPS = timedelta(minutes=3)
AIRFLOW_STATE = {"success": "succeeded", "failed": "failed", "running": "running", "queued": "running"}


def _n(count: int, one: str, many: str | None = None) -> str:
    return f"{count:,} {one if count == 1 else many or one + 's'}"


def _collected(r: dict) -> str:
    parts = [f"{_n(r['read'], 'new file')} read" if r.get("read") else "No new files"]
    if r.get("unreadable"):
        parts.append(f"{r['unreadable']:,} could not be read")
    if r.get("unavailable"):
        parts.append(f"{r['unavailable']:,} will be tried again")
    told = ", ".join(parts)
    if r.get("failed_sources"):
        told += f". {', '.join(r['failed_sources'])} could not be reached"
    return told


def _matched(r: dict) -> str:
    parts = [f"{r['filed']:,} filed"] if r.get("filed") else []
    if r.get("for_people"):
        parts.append(f"{r['for_people']:,} for a person")
    if r.get("no_match"):
        parts.append(f"{r['no_match']:,} with no match")
    return ", ".join(parts) or "Nothing new to file"


def _checked(r: dict) -> str:
    checks = r.get("checks") or []
    failed = [c["title"] for c in checks if not c["passed"]]
    if not failed:
        return f"All {len(checks)} passed"
    return f"{len(checks) - len(failed)} of {len(checks)} passed. Look at: {', '.join(failed)}"


def _catalogued(r: dict) -> str:
    return "No catalogue connected" if r.get("skipped") else f"{_n(r.get('proposals') or 0, 'entry', 'entries')} sent"


def _trained(r: dict) -> str:
    return "A better matcher is live" if r.get("promoted") else "Kept the current matcher: the new one was not better"


SENTENCES = {JobKind.INGEST: _collected, JobKind.RESOLVE: _matched, JobKind.QUALITY: _checked,
             JobKind.CATALOG: _catalogued, JobKind.TRAIN: _trained}


def _attention(kind: str, result: dict) -> str | None:
    """What a finished step still wants someone to look at."""
    if kind == JobKind.INGEST and result.get("failed_sources"):
        name, reason = next(iter(result["failed_sources"].items()))
        return f"{name}: {reason}"
    if kind == JobKind.QUALITY:
        return next((c["detail"] for c in result.get("checks") or [] if not c["passed"]), None)
    return None


def _utc(moment: datetime | str | None) -> datetime | None:
    if moment is None:
        return None
    parsed = datetime.fromisoformat(moment) if isinstance(moment, str) else moment
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _step(kind: str, status: str, started: datetime | None, finished: datetime | None, result: dict | None,
          message: str | None = None, attempts: int = 1, job: Job | None = None) -> dict:
    """One step, in the shape the console draws."""
    state = {JobStatus.QUEUED: "waiting", JobStatus.RUNNING: "running", JobStatus.SUCCEEDED: "done",
             JobStatus.FAILED: "failed"}[JobStatus(status)]
    known = bool(result) and state in ("done", "failed")
    summary = SENTENCES[JobKind(kind)](result) if known else None
    return {
        "key": kind, "label": STEP_LABELS[JobKind(kind)], "state": state, "started_at": started,
        "seconds": round((finished - started).total_seconds(), 1) if started and finished else None,
        "summary": summary, "attention": _attention(kind, result) if known else None,
        "error": message if state == "failed" else None, "attempts": attempts,
        "progress": {"done": job.done, "total": job.total} if job and state == "running" and job.total else None,
    }


def _blank(kind: str) -> dict:
    return {"key": kind, "label": STEP_LABELS[JobKind(kind)], "state": "waiting", "started_at": None, "seconds": None,
            "summary": None, "attention": None, "error": None, "attempts": 0, "progress": None}


def _steps_inside(job: Job) -> list[dict]:
    """A PIPELINE job carries its steps in its result."""
    stored = (job.result or {}).get("steps") or []
    if not stored and job.status == JobStatus.FAILED:  # it never got as far as recording one
        stored = [{"kind": JobKind.INGEST, "status": JobStatus.FAILED}]
    steps = []
    for s in stored:
        status = s["status"]
        if status == JobStatus.RUNNING and job.status == JobStatus.FAILED:
            status = JobStatus.FAILED  # the worker went away in the middle of it
        steps.append(_step(s["kind"], status, _utc(s.get("started_at")), _utc(s.get("finished_at")), s.get("result"),
                           s.get("message") or job.message, max(job.attempts or 1, 1), job))
    return steps


def _is_airflows(run: Run) -> bool:
    return (run.key or "").split("/")[0] in DAGS.values()


def _steps(run: Run, jobs: Sequence[Job]) -> list[dict]:
    """Every step of the run in order, including those it has not reached."""
    if jobs and jobs[-1].kind == JobKind.PIPELINE:
        if jobs[-1].status == JobStatus.SUCCEEDED and not (jobs[-1].result or {}).get("steps"):
            return []  # from before steps were recorded
        found, expected = _steps_inside(jobs[-1]), WHOLE[Pipeline.DOCUMENTS]
    else:
        tries: dict[str, list[Job]] = {}
        for job in jobs:  # a retry is another job of the same kind; the last one counts
            tries.setdefault(job.kind, []).append(job)
        found = [_step(kind, same[-1].status, _utc(same[-1].created_at), _utc(same[-1].finished_at), same[-1].result,
                       same[-1].message, len(same), same[-1]) for kind, same in tries.items()]
        expected = WHOLE[Pipeline(run.pipeline)] if _is_airflows(run) or not jobs else tuple(tries)
    by_kind = {s["key"]: s for s in found}
    return [by_kind.get(kind) or _blank(kind) for kind in expected]


def _state(steps: list[dict], last_change: datetime, airflow: str | None, started: bool) -> str:
    states = {s["state"] for s in steps}
    if states <= {"done"}:  # also a run from before steps were recorded, which has none
        return "succeeded"
    if airflow in AIRFLOW_STATE:
        return AIRFLOW_STATE[airflow]
    if "failed" in states:
        return "failed"
    if "running" in states or (started and states == {"waiting"}):  # waiting for a free worker
        return "running"
    return "running" if datetime.now(UTC) - last_change < BETWEEN_STEPS else "failed"


def _problem(steps: list[dict]) -> dict:
    """What went wrong and what to do about it, for a run that stopped."""
    broken = next((s for s in steps if s["state"] == "failed"), None)
    if broken is None:
        began = any(s["state"] == "done" for s in steps)
        return {"title": "The run stopped between two steps" if began else "The run never started",
                "detail": f"Airflow did not start the {'next' if began else 'first'} step.",
                "fix": "Run it again. If it keeps happening, open Airflow and read the log of the last task."}
    if broken["key"] == JobKind.QUALITY:
        return {"title": "A safety check failed", "detail": broken["attention"] or broken["error"],
                "fix": "Open Matching to see every check. Correct the documents it names, then run it again."}
    if broken["key"] == JobKind.INGEST:
        return {"title": "Your sources could not be read", "detail": broken["error"],
                "fix": "Open Sources, test the connection, then run it again."}
    return {"title": f"“{broken['label']}” did not finish", "detail": broken["error"],
            "fix": "Run it again. Work already done is kept. If it fails twice, look at System health."}


def _summary(steps: list[dict]) -> str:
    """The run in one line: the steps that did something, else that there was nothing to do."""
    by_kind = {s["key"]: s["summary"] for s in steps if s["summary"]}
    if JobKind.TRAIN in by_kind:
        return by_kind[JobKind.TRAIN]
    told = [by_kind[k] for k in (JobKind.INGEST, JobKind.RESOLVE) if k in by_kind]
    told = [t for t in told if t not in ("No new files", "Nothing new to file")]
    if told:
        return " · ".join(told)
    if JobKind.INGEST in by_kind or JobKind.RESOLVE in by_kind:
        return "Nothing new"
    return next(iter(by_kind.values()), "")


def describe(run: Run, jobs: Sequence[Job], airflow: str | None = None) -> dict:
    """One run for the console. ``airflow`` is Airflow's own word for its state, when it has one."""
    steps = _steps(run, jobs)
    changes = [_utc(j.finished_at or j.created_at) for j in jobs] or [_utc(run.created_at)]
    state = _state(steps, max(changes), airflow, bool(jobs))
    if state == "running":  # a failed step of a run Airflow is still busy with will be tried again
        for step in steps:
            if step["state"] == "failed":
                step["state"] = "retrying"
    finished = max(changes) if state != "running" else None
    started = _utc(run.created_at)
    single = len(steps) == 1
    return {
        "id": run.id, "pipeline": run.pipeline, "state": state,
        "label": SINGLE_LABELS[JobKind(steps[0]["key"])] if single else "Full run",
        "trigger": run.trigger, "started_by": run.started_by, "started_at": started, "finished_at": finished,
        "seconds": round((finished - started).total_seconds(), 1) if finished else None,
        "summary": _summary(steps), "steps": steps, "problem": _problem(steps) if state == "failed" else None,
    }


def latest_checks(session: Session) -> dict:
    """The most recent safety checks, whether they ran on their own or as a step of a whole run."""
    recent = select(Job).where(Job.kind.in_((JobKind.QUALITY, JobKind.PIPELINE)), Job.result.is_not(None))
    for job in session.scalars(recent.order_by(Job.id.desc()).limit(20)):
        steps = job.result.get("steps", [{"kind": job.kind, "result": job.result, "status": job.status}])
        for step in steps:
            if step["kind"] == JobKind.QUALITY and step.get("result"):
                return {"job_id": job.id, "finished_at": job.finished_at, "status": step["status"], **step["result"]}
    return {"job_id": None, "checks": []}


def _jobs_of(session: Session, run_ids: Iterable[int]) -> dict[int, list[Job]]:
    grouped: dict[int, list[Job]] = {}
    for job in session.scalars(select(Job).where(Job.run_id.in_(list(run_ids))).order_by(Job.id)):
        grouped.setdefault(job.run_id, []).append(job)
    return grouped


def page_of_runs(session: Session, pipeline: Pipeline, params: PageParams, airflow_states: dict[str, str],
                 hide_quiet: bool = False) -> dict:
    """One page of a pipeline's runs, newest first, in three queries however many runs there are."""
    stmt = select(Run).where(Run.pipeline == pipeline)
    if hide_quiet:
        stmt = stmt.where(Run.quiet.is_not(True))
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    runs = session.scalars(stmt.order_by(Run.id.desc()).offset((params.page - 1) * params.page_size)
                           .limit(params.page_size)).all()
    jobs = _jobs_of(session, [r.id for r in runs])
    items = [describe(r, jobs.get(r.id, []), airflow_states.get(r.key or "")) for r in runs]
    return {"items": items, "total": total, "page": params.page, "page_size": params.page_size}
