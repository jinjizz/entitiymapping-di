"""Settings: the people who use the console, their open sessions, and access tokens for machines."""

import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from propdocs_api.identity import second_factor
from propdocs_api.identity.session import end_sessions, require_admin
from propdocs_api.identity.store import record
from propdocs_api.schemas.common import PageParams
from propdocs_api.services.queries import paginate
from propdocs_core.constants import PlatformAction, Role, TokenScope
from propdocs_core.crypto import hash_token
from propdocs_core.db import get_session
from propdocs_core.models import ApiToken, User, UserSession

ROUTER = APIRouter(prefix="/api/admin/platform", tags=["admin-platform"])
ROLES = tuple(Role)
TOKEN_PREFIX = "pdr_"
TOKEN_DAYS, TOKEN_MAX_DAYS = 90, 365


class UserIn(BaseModel):
    role: str | None = None
    active: bool | None = None


class TokenIn(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    scope: TokenScope = TokenScope.MCP
    days: int = Field(TOKEN_DAYS, ge=1, le=TOKEN_MAX_DAYS)


def _user(session: Session, user_id: int) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(404, "unknown user")
    return user


@ROUTER.get("/users")
def users(q: str = "", params: PageParams = Depends(), session: Session = Depends(get_session),
          _: str = Depends(require_admin)) -> dict:
    """People, the most recent sign-in first, one page at a time; ``q`` looks in names and addresses."""
    open_now = (select(func.count()).select_from(UserSession).where(
        UserSession.user_id == User.id, UserSession.revoked_at.is_(None), UserSession.expires_at > datetime.now(UTC))
        .correlate(User).scalar_subquery())
    stmt = select(User, open_now).order_by(User.last_sign_in_at.desc().nulls_last(), User.id)
    if q.strip():
        stmt = stmt.where(or_(User.email.icontains(q.strip(), autoescape=True),
                              User.name.icontains(q.strip(), autoescape=True)))
    rows, total = paginate(session, stmt, params)
    items = [{"id": u.id, "email": u.email, "name": u.name, "provider": u.provider, "role": u.role,
              "active": u.active, "last_sign_in_at": u.last_sign_in_at, "sessions": sessions,
              "second_factor": u.totp_confirmed_at is not None} for u, sessions in rows]
    return {"items": items, "total": total, "page": params.page, "page_size": params.page_size}


@ROUTER.patch("/users/{user_id}")
def update_user(user_id: int, body: UserIn, session: Session = Depends(get_session),
                actor: str = Depends(require_admin)) -> dict:
    """Change a role, or take access away. Both hold from the person's next click; no sign-out is needed."""
    user = _user(session, user_id)
    if body.role is not None:
        if body.role not in ROLES:
            raise HTTPException(422, f"role must be one of {', '.join(ROLES)}")
        user.role = body.role
    if body.active is not None:
        user.active = body.active
        if not user.active:
            end_sessions(session, user.id)  # so that giving access back does not revive an old browser
    record(session, PlatformAction.ACCESS_UPDATED, actor, user.email, f"role={user.role} active={user.active}")
    session.commit()
    return {"id": user.id, "role": user.role, "active": user.active}


@ROUTER.post("/users/{user_id}/sign-out")
def sign_out_user(user_id: int, session: Session = Depends(get_session), actor: str = Depends(require_admin)) -> dict:
    """End every open session of a person: a lost laptop, a shared computer."""
    user = _user(session, user_id)
    ended = end_sessions(session, user.id)
    record(session, PlatformAction.SESSIONS_ENDED, actor, user.email, f"{ended} sessions")
    session.commit()
    return {"ended": ended}


@ROUTER.delete("/users/{user_id}/second-factor")
def reset_second_factor(user_id: int, session: Session = Depends(get_session),
                        actor: str = Depends(require_admin)) -> dict:
    """For a lost phone: forget the authenticator app and sign the person out. They set up a new one next time."""
    user = _user(session, user_id)
    second_factor.reset(user)
    end_sessions(session, user.id)
    record(session, PlatformAction.SECOND_FACTOR, actor, user.email, "reset by an administrator")
    session.commit()
    return {"reset": user.id}


@ROUTER.get("/tokens")
def tokens(session: Session = Depends(get_session), _: str = Depends(require_admin)) -> list[dict]:
    """Tokens that were not revoked, the ones that ended included, so a broken integration explains itself."""
    rows = session.scalars(select(ApiToken).where(ApiToken.revoked.is_(False)).order_by(ApiToken.id.desc()))
    return [{"id": t.id, "label": t.label, "prefix": t.prefix, "scope": t.scope or TokenScope.MCP,
             "created_by": t.created_by, "created_at": t.created_at, "last_used_at": t.last_used_at,
             "expires_at": t.expires_at} for t in rows]


@ROUTER.post("/tokens")
def create_token(body: TokenIn, session: Session = Depends(get_session), actor: str = Depends(require_admin)) -> dict:
    """A new token for one purpose. The answer is the only time its value leaves the server."""
    plain = TOKEN_PREFIX + secrets.token_urlsafe(32)
    token = ApiToken(label=body.label.strip(), token_hash=hash_token(plain), prefix=plain[:10], created_by=actor,
                     scope=body.scope, expires_at=datetime.now(UTC) + timedelta(days=body.days))
    session.add(token)
    record(session, PlatformAction.MCP_TOKEN_CREATED, actor, body.label, f"{body.scope}, {body.days} days")
    session.commit()
    return {"id": token.id, "label": token.label, "token": plain, "expires_at": token.expires_at}


@ROUTER.delete("/tokens/{token_id}")
def revoke_token(token_id: int, session: Session = Depends(get_session), actor: str = Depends(require_admin)) -> dict:
    """Stop a token at once."""
    token = session.get(ApiToken, token_id)
    if token is None:
        raise HTTPException(404, "unknown token")
    token.revoked = True
    record(session, PlatformAction.MCP_TOKEN_REVOKED, actor, token.label)
    session.commit()
    return {"revoked": token_id}
