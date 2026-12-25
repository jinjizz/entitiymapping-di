from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String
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
    ocr_languages: Mapped[str | None] = mapped_column(String(1000), nullable=True)  # installed here, joined by "+"


class SchemaMigration(Base):
    """Which numbered schema steps this database has had (see ``propdocs_core.migrations``)."""

    __tablename__ = "SCHEMA_MIGRATIONS"

    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MatchModel(Base):
    """Model registry: every trained matching model, its parameters and its held-out evaluation.

    At most one row is active. Decisions record the version they were made with, so an audit can always
    answer which model, with which weights, said what, even after the model is retrained."""

    __tablename__ = "MATCH_MODELS"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[str] = mapped_column(String(40), unique=True)
    kind: Mapped[str] = mapped_column(String(24))  # FELLEGI_SUNTER
    params: Mapped[dict] = mapped_column(JSON)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    trained_by: Mapped[str] = mapped_column(String(200))
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
