from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from propdocs_core.constants import JobStatus
from propdocs_core.db import Base
from propdocs_core.models.document import utcnow


class Job(Base):
    """A tracked pipeline run with progress, so the UI can poll it."""

    __tablename__ = "JOBS"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(12), default=JobStatus.QUEUED)
    total: Mapped[int] = mapped_column(Integer, default=0)
    done: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(String(400), nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # structured outcome (checks, metrics)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
