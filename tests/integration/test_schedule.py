"""The engine's own timetable, handing work over at a deploy, and the hourly tidy-up."""

import threading
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, func, select, update

from propdocs_core.config import SETTINGS
from propdocs_core.constants import JobKind, JobStatus, Pipeline, RunTrigger
from propdocs_core.db import ENGINE, init_db, session_scope
from propdocs_core.jobs import enqueue_job, start_if_idle
from propdocs_core.models import ConnectorCall, EngineHeartbeat, Enquiry, Job, JobPart, PlatformEvent, Run
from propdocs_engine import queue, schedule
from propdocs_engine.worker import EngineWorker

LONG_AGO = datetime.now(UTC) - timedelta(days=400)


@pytest.fixture(autouse=True)
def _no_work_left(monkeypatch: pytest.MonkeyPatch):  # noqa: ANN202
    init_db()
    with session_scope() as session:
        for model in (JobPart, Job, Run):
            session.execute(delete(model))
    monkeypatch.setattr(SETTINGS, "LEARNING_SCHEDULE", "off")
    yield
    queue.STOPPING.clear()


def _jobs() -> int:
    with session_scope() as session:
        return session.scalar(select(func.count()).select_from(Job)) or 0


def _at_once(work, times: int = 8) -> list:  # noqa: ANN001
    """The same call from several threads, released together."""
    gate, results = threading.Barrier(times), []

    def one() -> None:
        gate.wait()
        results.append(work())

    threads = [threading.Thread(target=one) for _ in range(times)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


@pytest.mark.skipif(ENGINE.dialect.name != "postgresql", reason="needs Postgres: SQLite has one writer")
def test_many_workers_start_one_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "SYNC_INTERVAL_SECONDS", 300)
    assert sum(map(len, _at_once(lambda: schedule.start_what_is_due(LONG_AGO)))) == 1
    assert _jobs() == 1
    with session_scope() as session:
        session.execute(update(Job).values(status=JobStatus.SUCCEEDED))
    assert schedule.start_what_is_due(LONG_AGO) == []  # finished, but the interval has not passed
    with session_scope() as session:
        session.execute(update(Run).values(created_at=datetime.now(UTC) - timedelta(seconds=301)))
    assert len(schedule.start_what_is_due(datetime.now(UTC))) == 1  # also for a worker that has just started


@pytest.mark.skipif(ENGINE.dialect.name != "postgresql", reason="needs Postgres: SQLite has one writer")
def test_pressing_run_now_twice_starts_one_run() -> None:
    started = _at_once(lambda: start_if_idle(JobKind.PIPELINE, Pipeline.DOCUMENTS, RunTrigger.PERSON, "a@test"))
    assert len([job for job in started if job]) == 1 and _jobs() == 1


def test_airflow_keeps_the_schedule_when_it_is_there(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "SYNC_INTERVAL_SECONDS", 1)
    monkeypatch.setattr(SETTINGS, "SCHEDULER", "airflow")
    assert schedule.start_what_is_due(LONG_AGO) == []


def test_a_deploy_hands_the_job_over_without_using_up_attempts(monkeypatch: pytest.MonkeyPatch) -> None:
    from propdocs_engine import worker as worker_module

    job_id = enqueue_job(JobKind.RESOLVE)

    def _asked_to_stop(*_: object) -> None:
        raise queue.HandedBackError

    monkeypatch.setattr(worker_module, "run_job", _asked_to_stop)
    for _ in range(queue.MAX_ATTEMPTS + 2):  # more deploys during one run than it has attempts
        assert EngineWorker().work()
        with session_scope() as session:
            assert session.get(Job, job_id).status == JobStatus.QUEUED  # at once, not when a lease runs out
    claim, _ = queue.claim_job("last")
    assert claim.attempt == queue.MAX_ATTEMPTS + 3  # the fence only goes up


def test_tidying_up_removes_the_old_and_never_the_history(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "KEEP_CLOSED_ENQUIRIES_DAYS", 30)
    with session_scope() as session:
        run = Run(pipeline=Pipeline.DOCUMENTS, key="old", trigger=RunTrigger.PERSON, created_at=LONG_AGO)
        session.add(run)
        session.flush()
        session.add_all([
            Job(kind=JobKind.QUALITY, status=JobStatus.SUCCEEDED, created_at=LONG_AGO, run_id=run.id),
            Job(kind=JobKind.QUALITY, status=JobStatus.SUCCEEDED),
            ConnectorCall(tool="old", outcome="OK", duration_ms=1, created_at=LONG_AGO),
            ConnectorCall(tool="new", outcome="OK", duration_ms=1),
            EngineHeartbeat(worker_id="gone", hostname="gone", last_seen_at=LONG_AGO),
            *(Enquiry(name="A", email="a@x.example", topic="GENERAL", message="…", status=status,
                      created_at=LONG_AGO, updated_at=LONG_AGO) for status in ("CLOSED", "NEW")),
            PlatformEvent(action="SIGN_IN", actor="old@test", created_at=LONG_AGO)])
    with session_scope() as session:
        history = session.scalar(select(func.count()).select_from(PlatformEvent))
    removed = schedule.tidy_up()
    assert {"jobs", "runs", "connector calls", "workers", "closed enquiries"} <= set(removed)
    with session_scope() as session:
        assert _jobs() == 1
        assert set(session.scalars(select(ConnectorCall.tool))) >= {"new"}
        assert "old" not in set(session.scalars(select(ConnectorCall.tool)))
        assert session.scalar(select(func.count()).select_from(Enquiry).where(Enquiry.status == "NEW")) >= 1
        assert session.scalar(select(func.count()).select_from(PlatformEvent)) == history + 1  # the deletion itself
