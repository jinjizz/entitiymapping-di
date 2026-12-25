"""Console sessions: a random token in an HTTP-only cookie, everything else in the database.

The role and whether the account is active are read on every request, so signing someone out, changing their role or
deactivating them works on their next click, on every replica. A session ends after ``SESSION_HOURS``, after
``SESSION_IDLE_MINUTES`` without use, or when someone ends it.

With sign-in required, the actor recorded on decisions is the signed-in person, never a header the browser could set.
Without it (open demo mode), the console's ``X-Actor`` header names the reviewer.
"""

import secrets
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, Header, HTTPException, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from propdocs_api.identity import second_factor
from propdocs_api.identity.client import client_address
from propdocs_api.identity.store import sign_in_required
from propdocs_core.config import SETTINGS
from propdocs_core.crypto import hash_token, signing_key, token_hashes
from propdocs_core.db import get_session
from propdocs_core.models import User, UserSession

SIGNIN_COOKIE = "pdr_signin"
SIGNIN_TTL_MINUTES = 10
TOUCH_EVERY = timedelta(seconds=60)
ALGORITHM = "HS256"


def session_cookie() -> str:
    """Over HTTPS the name carries ``__Host-``: browsers then refuse one set by any other host, sub-domains included."""
    return "__Host-pdr_session" if SETTINGS.SESSION_COOKIE_SECURE else "pdr_session"


# ---- signed values that need no storage -----------------------------------------------------------------------


def signed(payload: dict, purpose: str, minutes: int) -> str:
    """A token only this installation can make, good for one purpose and a limited time."""
    now = datetime.now(UTC)
    return jwt.encode({**payload, "iat": now, "exp": now + timedelta(minutes=minutes), "aud": purpose},
                      signing_key(purpose), ALGORITHM)


def verified(token: str | None, purpose: str) -> dict | None:
    """The payload of a token made by ``signed`` for this purpose, or None."""
    if not token:
        return None
    try:
        return jwt.decode(token, signing_key(purpose), algorithms=[ALGORITHM], audience=purpose)
    except jwt.PyJWTError:
        return None


def start_signin(response: Response, provider: str, cross_site: bool = False, **details: str) -> None:
    """Remember in this browser which sign-in it began, so an answer meant for another browser is refused.

    ``cross_site``: a SAML directory answers with a form posted from its own site, which only a ``SameSite=None`` cookie
    survives; browsers accept that only as a secure one."""
    response.set_cookie(SIGNIN_COOKIE, signed({"provider": provider, **details}, "signin", SIGNIN_TTL_MINUTES),
                        max_age=SIGNIN_TTL_MINUTES * 60, httponly=True, path="/",
                        samesite="none" if cross_site else "lax", secure=cross_site or SETTINGS.SESSION_COOKIE_SECURE)


def pending_signin(request: Request) -> dict | None:
    return verified(request.cookies.get(SIGNIN_COOKIE), "signin")


# ---- sessions -------------------------------------------------------------------------------------------------


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(session_cookie(), token, max_age=SETTINGS.SESSION_HOURS * 3600, httponly=True, samesite="lax",
                        secure=SETTINGS.SESSION_COOKIE_SECURE, path="/")


def issue_session(session: Session, request: Request, response: Response, user: User, provider: str,
                  second_factor_proof: str | None = None) -> None:
    """Sign this browser in. ``second_factor_proof``: how the directory says a second factor was checked, if it did."""
    token = secrets.token_urlsafe(32)
    session.flush()
    session.add(UserSession(token_hash=hash_token(token), user_id=user.id, provider=provider,
                            second_factor=second_factor_proof, address=client_address(request),
                            browser=request.headers.get("user-agent", "")[:200] or None,
                            expires_at=datetime.now(UTC) + timedelta(hours=SETTINGS.SESSION_HOURS)))
    session.commit()
    _set_cookie(response, token)
    response.delete_cookie(SIGNIN_COOKIE, path="/")


def renew_token(session: Session, response: Response, session_id: int, second_factor_proof: str) -> None:
    """After the second step: the same session under a new token, so one seen before it is worth nothing."""
    token = secrets.token_urlsafe(32)
    session.execute(update(UserSession).where(UserSession.id == session_id)
                    .values(token_hash=hash_token(token), second_factor=second_factor_proof))
    _set_cookie(response, token)


def end_sessions(session: Session, user_id: int, only: int | None = None) -> int:
    """End one session of a user, or all of them. The caller commits. Returns how many were open."""
    stmt = update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if only is not None:
        stmt = stmt.where(UserSession.id == only)
    return session.execute(stmt.values(revoked_at=datetime.now(UTC))).rowcount or 0


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _look_up(token: str, session: Session) -> dict | None:
    found = session.execute(select(UserSession, User).join(User, User.id == UserSession.user_id).where(
        UserSession.token_hash.in_(token_hashes(token)), UserSession.revoked_at.is_(None),
        User.active.is_(True))).first()
    if found is None:
        return None
    row, user = found
    now, seen = datetime.now(UTC), _aware(row.last_seen_at)
    if now >= _aware(row.expires_at) or now - seen >= timedelta(minutes=SETTINGS.SESSION_IDLE_MINUTES):
        return None
    if now - seen >= TOUCH_EVERY:
        session.execute(update(UserSession).where(UserSession.id == row.id).values(last_seen_at=now))
        session.commit()
    return {"sid": row.id, "user_id": user.id, "sub": user.email, "name": user.name, "provider": row.provider,
            "role": user.role, "second_step": second_factor.missing_step(user, row)}


def any_session(request: Request, session: Session) -> dict | None:
    """The browser's session, also one that still owes its second step (``second_step`` says which)."""
    if not hasattr(request.state, "console_session"):
        token = request.cookies.get(session_cookie())
        request.state.console_session = _look_up(token, session) if token else None
    return request.state.console_session


def current_session(request: Request, session: Session) -> dict | None:
    """Who is signed in, completely. Someone who still owes the second step is not."""
    found = any_session(request, session)
    return found if found and not found["second_step"] else None


def end_session(response: Response) -> None:
    response.delete_cookie(session_cookie(), path="/", secure=SETTINGS.SESSION_COOKIE_SECURE, httponly=True)


def console_actor(request: Request, session: Session = Depends(get_session),
                  x_actor: str | None = Header(None)) -> str:
    """Who is acting on the console. Raises 401 when sign-in is required and there is no session."""
    signed_in = current_session(request, session)
    if signed_in:
        return str(signed_in["sub"])
    if sign_in_required(session):
        raise HTTPException(401, "sign in required")
    return (x_actor or "").strip()[:80]


def require_admin(request: Request, session: Session = Depends(get_session),
                  actor: str = Depends(console_actor)) -> str:
    """Settings changes: an ADMIN session when sign-in is required; anyone in demo mode."""
    signed_in = current_session(request, session)
    if sign_in_required(session) and (not signed_in or signed_in.get("role") != "ADMIN"):
        raise HTTPException(403, "administrator role required")
    return actor or "admin@console"
