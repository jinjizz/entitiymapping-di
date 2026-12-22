"""Console sessions: a signed, HTTP-only cookie issued after directory sign-in.

With ``REQUIRE_SIGN_IN`` on, every admin route needs a valid session and the actor recorded on decisions is
the signed-in person, never a header the browser could set. With it off (demo mode), the console's
``X-Actor`` header names the reviewer, exactly as before.
"""

from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, Header, HTTPException, Request, Response
from sqlalchemy.orm import Session

from propdocs_api.identity.store import sign_in_required
from propdocs_core.config import SETTINGS
from propdocs_core.crypto import signing_key
from propdocs_core.db import get_session

SESSION_COOKIE = "pdr_session"
SIGNIN_COOKIE = "pdr_signin"
SIGNIN_TTL_MINUTES = 10
ALGORITHM = "HS256"


def _encode(payload: dict, purpose: str, ttl: timedelta) -> str:
    now = datetime.now(UTC)
    return jwt.encode({**payload, "iat": now, "exp": now + ttl, "aud": purpose}, signing_key(purpose), ALGORITHM)


def _decode(token: str | None, purpose: str) -> dict | None:
    if not token:
        return None
    try:
        return jwt.decode(token, signing_key(purpose), algorithms=[ALGORITHM], audience=purpose)
    except jwt.PyJWTError:
        return None


def signed(payload: dict, purpose: str, minutes: int) -> str:
    """A token only this installation can make, good for one purpose and a limited time."""
    return _encode(payload, purpose, timedelta(minutes=minutes))


def verified(token: str | None, purpose: str) -> dict | None:
    """The payload of a token made by ``signed`` for this purpose, or None."""
    return _decode(token, purpose)


def _set(response: Response, name: str, value: str, max_age: int) -> None:
    response.set_cookie(name, value, max_age=max_age, httponly=True, samesite="lax",
                        secure=SETTINGS.SESSION_COOKIE_SECURE, path="/")


def start_signin(response: Response, provider: str, state: str, nonce: str, verifier: str) -> None:
    token = _encode({"provider": provider, "state": state, "nonce": nonce, "verifier": verifier},
                    "signin", timedelta(minutes=SIGNIN_TTL_MINUTES))
    _set(response, SIGNIN_COOKIE, token, SIGNIN_TTL_MINUTES * 60)


def pending_signin(request: Request) -> dict | None:
    return _decode(request.cookies.get(SIGNIN_COOKIE), "signin")


def issue_session(response: Response, email: str, name: str | None, provider: str, role: str) -> None:
    token = _encode({"sub": email, "name": name, "provider": provider, "role": role}, "session",
                    timedelta(hours=SETTINGS.SESSION_HOURS))
    _set(response, SESSION_COOKIE, token, SETTINGS.SESSION_HOURS * 3600)
    response.delete_cookie(SIGNIN_COOKIE, path="/")


def end_session(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")


def current_session(request: Request) -> dict | None:
    return _decode(request.cookies.get(SESSION_COOKIE), "session")


def console_actor(request: Request, session: Session = Depends(get_session),
                  x_actor: str | None = Header(None)) -> str:
    """Who is acting on the console. Raises 401 when sign-in is required and there is no session."""
    signed_in = current_session(request)
    if signed_in:
        return str(signed_in["sub"])
    if sign_in_required(session):
        raise HTTPException(401, "sign in required")
    return (x_actor or "").strip()[:120]


def require_admin(request: Request, session: Session = Depends(get_session),
                  actor: str = Depends(console_actor)) -> str:
    """Settings changes: an ADMIN session when sign-in is required; anyone in demo mode."""
    signed_in = current_session(request)
    if sign_in_required(session) and (not signed_in or signed_in.get("role") != "ADMIN"):
        raise HTTPException(403, "administrator role required")
    return actor or "admin@console"
