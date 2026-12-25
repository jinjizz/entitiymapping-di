"""Who a verified sign-in belongs to: finding or creating the account, refusing the ones that were removed."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from propdocs_api.identity.store import record
from propdocs_core.constants import DEMO_PROVIDER as DEMO
from propdocs_core.constants import SETUP_PROVIDER, PlatformAction, Role
from propdocs_core.models import User

NOT_REAL_PEOPLE = (SETUP_PROVIDER, DEMO)


class RefusedError(ValueError):
    """The person may not come in, with a sentence that says why."""


def find(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(User.email == email.lower()))


def _role_for(session: Session, user: User | None) -> str:
    """A known person keeps their role. The first person ever through a directory administers PropDocs, also when the
    directory had created the account beforehand; everyone after that starts in the documents team."""
    if user is not None and user.last_sign_in_at is not None:
        return user.role
    has_admin = session.scalar(select(func.count()).select_from(User).where(
        User.role == Role.ADMIN, User.provider.not_in(NOT_REAL_PEOPLE)))
    if not has_admin:
        return Role.ADMIN
    return user.role if user is not None else Role.DOCUMENT_MANAGER


def admit(session: Session, provider: str, email: str, name: str | None, subject: str,
          role: Role | None = None) -> User:
    """The account of someone their directory has verified; made at their first sign-in. The caller commits."""
    email = email.lower()
    user = find(session, email)
    if user is not None and not user.active:
        refuse(session, provider, email, "account deactivated in PropDocs", "your PropDocs access has been removed")
    chosen = role or _role_for(session, user)
    if user is None:
        user = User(email=email, provider=provider, subject=subject, role=chosen, active=True)
        session.add(user)
    elif role is None:
        user.role = chosen
    user.name, user.last_sign_in_at = name or user.name, datetime.now(UTC)
    record(session, PlatformAction.SIGN_IN, email, provider, f"role={user.role}")
    return user


def refuse(session: Session, provider: str, email: str, reason: str, told: str | None = None) -> None:
    """Record a refused sign-in, then raise. ``told`` is what the person reads, when it differs from the record."""
    record(session, PlatformAction.SIGN_IN_DENIED, (email or "unknown")[:200], provider, reason)
    session.commit()
    raise RefusedError(told or reason)
