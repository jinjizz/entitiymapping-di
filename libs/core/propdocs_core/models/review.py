from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from propdocs_core.db import Base
from propdocs_core.models.document import utcnow


class MatchCandidate(Base):
    """Top-K scored property candidates for a document, with explanation."""

    __tablename__ = "MATCH_CANDIDATES"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("DOCUMENTS.id", ondelete="CASCADE"), index=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("PROPERTIES.id"), index=True)
    rank: Mapped[int] = mapped_column(Integer)
    score: Mapped[float] = mapped_column(Float)
    reason: Mapped[str] = mapped_column(String(200))
    features: Mapped[dict] = mapped_column(JSON, default=dict)


class Assignment(Base):
    """An accepted document -> property mapping. Usually one per document.

    A document about several properties (a portfolio lease, a rent roll) has one row for each. The lowest id is the
    primary one; only a person can add more, so the engine never spreads a document by itself."""

    __tablename__ = "ASSIGNMENTS"
    __table_args__ = (UniqueConstraint("document_id", "property_id", name="uq_assignment_document_property"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("DOCUMENTS.id", ondelete="CASCADE"), index=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("PROPERTIES.id"), index=True)
    method: Mapped[str] = mapped_column(String(8))
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_human_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    superseded_by_document_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AuditLog(Base):
    """Append-only record of every engine and human decision."""

    __tablename__ = "AUDIT_LOG"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("DOCUMENTS.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(24), index=True)
    actor: Mapped[str] = mapped_column(String(200))
    method: Mapped[str] = mapped_column(String(8))
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    from_property_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    to_property_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # Which scorer/model and which routing policy made an engine decision (null for human actions).
    model_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    policy_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class SpotCheck(Base):
    """An automatically filed document picked at random for a person to confirm.

    Reviewers only see what the matcher was unsure of, so their corrections say nothing about what it was sure of.
    A random sample does: it is the only honest measure of how often automatic filing is wrong."""

    __tablename__ = "SPOT_CHECKS"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("DOCUMENTS.id", ondelete="CASCADE"), unique=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("PROPERTIES.id"))  # where the matcher filed it
    model_version: Mapped[str] = mapped_column(String(40))
    score: Mapped[float] = mapped_column(Float)
    was_right: Mapped[bool | None] = mapped_column(Boolean, nullable=True, index=True)  # null until checked
    checked_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Alias(Base):
    """Human-confirmed (token, doc type) -> property. Checked first on every later run (the feedback loop).
    Scoped by doc type so one correction never auto-approves a different kind of document."""

    __tablename__ = "ALIASES"
    __table_args__ = (UniqueConstraint("alias_text", "doc_type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    alias_text: Mapped[str] = mapped_column(String(200), index=True)
    doc_type: Mapped[str] = mapped_column(String(24))
    property_id: Mapped[int] = mapped_column(ForeignKey("PROPERTIES.id"))
    source_document_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
