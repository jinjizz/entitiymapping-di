from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from propdocs_core.constants import JobStatus
from propdocs_core.db import Base
from propdocs_core.models.document import utcnow


class Run(Base):
    """One trip through the pipeline, as people see it: who or what started it, and the jobs that did the work.

    The engine's own schedule does a whole run in one job. Airflow does it in one job per step. Both hang off
    a row here, so the console shows the same run either way."""

    __tablename__ = "RUNS"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pipeline: Mapped[str] = mapped_column(String(16), index=True)
    # The scheduler's own name for the run ("<dag>/<run id>"), so a later step or a retry finds this row.
    key: Mapped[str | None] = mapped_column(String(300), unique=True, nullable=True)
    trigger: Mapped[str] = mapped_column(String(12))
    started_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    quiet: Mapped[bool | None] = mapped_column(nullable=True)  # it finished and found nothing to do
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Job(Base):
    """One piece of pipeline work with progress, so the UI can poll it.

    A running job is held on a lease its worker keeps renewing. When the worker dies the lease runs out and
    another worker takes the job over, up to a limit of attempts."""

    __tablename__ = "JOBS"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("RUNS.id"), index=True, nullable=True)
    kind: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(12), default=JobStatus.QUEUED, index=True)
    total: Mapped[int] = mapped_column(Integer, default=0)
    done: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(String(400), nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # structured outcome (checks, metrics)
    worker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    handed_back: Mapped[int | None] = mapped_column(Integer, nullable=True)  # attempts ended by a planned stop
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class JobPart(Base):
    """A slice of a job's documents that any worker can take.

    Splitting is what makes adding workers useful: without parts, one worker carries a whole run however many
    are idle. A part is written in one transaction that also closes it, so a worker that lost its lease cannot
    leave half-done or duplicate results behind."""

    __tablename__ = "JOB_PARTS"
    __table_args__ = (Index("ix_JOB_PARTS_claim", "status", "job_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("JOBS.id", ondelete="CASCADE"), index=True)
    stage: Mapped[str] = mapped_column(String(16))
    options: Mapped[dict] = mapped_column(JSON, default=dict)
    document_ids: Mapped[list] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(12), default=JobStatus.QUEUED)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    worker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(String(400), nullable=True)
