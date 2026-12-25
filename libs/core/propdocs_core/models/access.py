"""Who is signed in, and which requests have already been answered."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from propdocs_core.db import Base
from propdocs_core.models.document import utcnow


class UserSession(Base):
    """One signed-in browser. The cookie holds a random token; only its hash is here.

    Role and access are read from USERS on every request, so taking them away works at once, on every replica."""

    __tablename__ = "SESSIONS"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("USERS.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(16))
    second_factor: Mapped[str | None] = mapped_column(String(12), nullable=True)  # DIRECTORY | CODE | RECOVERY
    address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    browser: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class IdempotencyKey(Base):
    """A request that must happen once, and the answer it got. A repeat with the same key gets that answer."""

    __tablename__ = "IDEMPOTENCY_KEYS"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)  # hash of who, what and the caller's key
    request_hash: Mapped[str] = mapped_column(String(64))
    response_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)  # null while the first is running
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
