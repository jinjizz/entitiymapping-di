"""Learning loop and quality gate on the seeded corpus: train, promote only if better, stamp versions, check."""

import pytest
from sqlalchemy import select

from propdocs_core.constants import JobKind, JobStatus
from propdocs_core.db import session_scope
from propdocs_core.jobs import enqueue_job
from propdocs_core.models import AuditLog, Job, MatchCandidate, MatchModel


@pytest.fixture(scope="module", autouse=True)
def seeded():
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all
    from propdocs_engine.pipeline.train import activate

    seed_all()
    run_pipeline()
    yield
    with session_scope() as session:
        activate(session, None)  # later modules expect the rule scorer
    seed_all()
    run_pipeline()


def _run(kind: JobKind) -> Job:
    from propdocs_engine.jobs import run_job

    job_id = enqueue_job(kind)
    run_job(job_id, kind)
    with session_scope() as session:
        return session.get(Job, job_id)


def test_rule_decisions_are_stamped_with_scorer_and_policy() -> None:
    with session_scope() as session:
        row = session.scalar(select(AuditLog).where(AuditLog.model_version.is_not(None)).limit(1))
        assert row.model_version == "rules-v1" and row.policy_version.startswith("policy-")


def test_training_promotes_a_better_model_and_rescoring_uses_it() -> None:
    job = _run(JobKind.TRAIN)
    assert job.status == JobStatus.SUCCEEDED, job.message
    challenger, champion = job.result["challenger"], job.result["champion"]
    assert challenger["holdout"]["precision"] >= 0.99
    assert challenger["holdout"]["recall"] > champion["holdout"]["recall"]
    assert job.result["promoted"] is True
    with session_scope() as session:
        active = session.scalars(select(MatchModel).where(MatchModel.is_active.is_(True))).all()
        assert [m.version for m in active] == [job.result["version"]]  # exactly one live model
        explained = session.scalar(select(MatchCandidate).where(MatchCandidate.reason.like("%bits%")).limit(1))
        assert explained is not None and explained.features["match_weight"][-1]["signal"] == "prior"
        stamped = session.scalar(select(AuditLog).where(AuditLog.model_version == job.result["version"]).limit(1))
        assert stamped is not None


def test_retraining_the_same_data_does_not_promote_twice() -> None:
    job = _run(JobKind.TRAIN)
    assert job.status == JobStatus.SUCCEEDED and job.result["promoted"] is False


def test_quality_gate_passes_and_reports_in_plain_language() -> None:
    job = _run(JobKind.QUALITY)
    assert job.status == JobStatus.SUCCEEDED, job.message
    checks = {c["key"]: c for c in job.result["checks"]}
    assert checks["publication_rule"]["passed"] and checks["publication_rule"]["value"] == 0
    assert checks["single_owner"]["passed"]
    assert all(c["detail"] and c["title"] for c in checks.values())


def test_quality_gate_fails_the_job_when_the_publication_rule_breaks() -> None:
    from propdocs_core.constants import DocStatus
    from propdocs_core.models import Assignment, Document
    from propdocs_core.publish import refresh_publication

    with session_scope() as session:
        doc = session.scalar(select(Document).where(Document.status == DocStatus.NEEDS_REVIEW).limit(1))
        top = session.scalar(select(MatchCandidate).where(MatchCandidate.document_id == doc.id,
                                                          MatchCandidate.rank == 1))
        session.add(Assignment(document_id=doc.id, property_id=top.property_id, method="AUTO", is_published=True))
    job = _run(JobKind.QUALITY)
    try:
        assert job.status == JobStatus.FAILED and "publication_rule" in job.message
        failed = {c["key"]: c for c in job.result["checks"]}["publication_rule"]
        assert not failed["passed"] and failed["value"] == 1
    finally:
        with session_scope() as session:
            session.query(Assignment).filter(Assignment.document_id == doc.id).delete()
            refresh_publication(session)
