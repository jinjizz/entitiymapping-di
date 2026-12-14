from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from propdocs_core.db import Base
from propdocs_core.models.document import utcnow


class EngineHeartbeat(Base):
    """One row per engine worker; the admin console reads it to show whether the engine is alive."""

    __tablename__ = "ENGINE_HEARTBEATS"

    worker_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    hostname: Mapped[str] = mapped_column(String(128))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    current_job_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    jobs_completed: Mapped[int] = mapped_column(Integer, default=0)
