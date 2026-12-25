from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from propdocs_core.constants import DocStatus, DocType, SourceKind
from propdocs_core.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Source(Base):
    """A connected document repository (SharePoint site, Drive, folder)."""

    __tablename__ = "SOURCES"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    kind: Mapped[str] = mapped_column(String(20), default=SourceKind.LOCAL_FOLDER)
    root: Mapped[str] = mapped_column(String(400))
    cursor: Mapped[str | None] = mapped_column(String(200), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Document(Base):
    """One file discovered in a source, plus what the PDF engine extracted."""

    __tablename__ = "DOCUMENTS"
    # The index answers "is this document public" without reading the documents: row-level security asks that for every
    # row the website looks at.
    __table_args__ = (UniqueConstraint("source_id", "rel_path"),
                      Index("ix_DOCUMENTS_public", "status", "doc_type", "id"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("SOURCES.id"), index=True)
    rel_path: Mapped[str] = mapped_column(String(400))
    folder: Mapped[str] = mapped_column(String(300))
    file_name: Mapped[str] = mapped_column(String(200))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    size_bytes: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    doc_type: Mapped[str] = mapped_column(String(24), default=DocType.UNKNOWN, index=True)
    text_excerpt: Mapped[str] = mapped_column(Text, default="")
    ocr_confidence: Mapped[float | None] = mapped_column(nullable=True)  # 0..100 when read from a scan
    status: Mapped[str] = mapped_column(String(20), default=DocStatus.NEW, index=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    top_score: Mapped[float | None] = mapped_column(nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
