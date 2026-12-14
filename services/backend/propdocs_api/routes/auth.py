"""Console sign-in through Microsoft Entra ID or Google Workspace (OpenID Connect, no broker)."""

import secrets
from datetime import UTC, datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from propdocs_api.identity import oidc
from propdocs_api.identity.providers import PROVIDERS
from propdocs_api.identity.session import (
    current_session,
    end_session,
    issue_session,
    pending_signin,
    start_signin,
)
from propdocs_api.identity.store import provider_row, provider_secret, record, sign_in_required
from propdocs_core.config import SETTINGS
from propdocs_core.constants import PlatformAction
from propdocs_core.db import get_session
from propdocs_core.models import User

ROUTER = APIRouter(prefix="/api/auth", tags=["auth"])
SIGNIN_PAGE = "/signin"


def _console(path: str) -> str:
    return f"{SETTINGS.ADMIN_PUBLIC_URL.rstrip('/')}{path}"


def _fail(reason: str) -> RedirectResponse:
    return RedirectResponse(_console(f"{SIGNIN_PAGE}?error={quote(reason)}"), status_code=303)


@ROUTER.get("/providers")
def providers(session: Session = Depends(get_session)) -> dict:
    """What the sign-in page offers. Public: names only, never configuration."""
    enabled = [{"id": pid, "name": p.name} for pid, p in PROVIDERS.items() if provider_row(session, pid).enabled]
    return {"providers": enabled, "sign_in_required": sign_in_required(session)}


@ROUTER.get("/me")
def me(request: Request, session: Session = Depends(get_session)) -> dict:
    signed_in = current_session(request)
    return {"signed_in": bool(signed_in), "sign_in_required": sign_in_required(session),
            "user": {"email": signed_in["sub"], "name": signed_in.get("name"), "role": signed_in.get("role"),
                     "provider": signed_in.get("provider")} if signed_in else None}


@ROUTER.get("/login/{provider_id}")
def login(provider_id: str, session: Session = Depends(get_session)) -> RedirectResponse:
    provider = PROVIDERS.get(provider_id.upper())
    if provider is None:
        raise HTTPException(404, "unknown identity provider")
    row = provider_row(session, provider.id)
    if not row.enabled:
        return _fail(f"{provider.name} sign-in is not enabled")
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    verifier, challenge = oidc.pkce_pair()
    try:
        url = oidc.authorize_url(provider, row.config, state, nonce, challenge)
    except oidc.OidcError as exc:
        return _fail(str(exc))
    response = RedirectResponse(url, status_code=303)
    start_signin(response, provider.id, state, nonce, verifier)
    return response


def _role_for(session: Session, email: str) -> str:
    existing = session.scalar(select(User).where(User.email == email))
    if existing:
        return existing.role
    has_admin = session.scalar(select(func.count()).select_from(User).where(User.role == "ADMIN"))
    return "REVIEWER" if has_admin else "ADMIN"  # the first person through a directory administers it


@ROUTER.get("/callback/{provider_id}")
def callback(provider_id: str, request: Request, code: str = "", state: str = "", error: str = "",
             error_description: str = "", session: Session = Depends(get_session)) -> RedirectResponse:
    provider = PROVIDERS.get(provider_id.upper())
    pending = pending_signin(request)
    if provider is None or pending is None or pending.get("provider") != provider.id:
        return _fail("sign-in expired or was started elsewhere; try again")
    if error:
        return _fail(error_description or error)
    if not secrets.compare_digest(state, str(pending.get("state", ""))):
        return _fail("sign-in state did not match")
    row = provider_row(session, provider.id)
    try:
        claims = oidc.exchange_code(provider, row.config, provider_secret(row), code, pending["verifier"],
                                    pending["nonce"])
    except oidc.OidcError as exc:
        return _fail(str(exc))
    email = str(claims.get("email") or claims.get("preferred_username") or "").lower()
    refusal = provider.organisation_check(row.config, claims) or (None if email else "directory sent no email")
    if refusal:
        record(session, PlatformAction.SIGN_IN_DENIED, email or "unknown", provider.id, refusal)
        session.commit()
        return _fail(refusal)
    user = session.scalar(select(User).where(User.email == email))
    if user is not None and not user.active:
        record(session, PlatformAction.SIGN_IN_DENIED, email, provider.id, "account deactivated in PropDocs")
        session.commit()
        return _fail("your PropDocs access has been removed")
    role = _role_for(session, email)
    if user is None:
        user = User(email=email, provider=provider.id, subject=str(claims.get("oid") or claims["sub"]), role=role)
        session.add(user)
    user.name, user.last_sign_in_at = claims.get("name"), datetime.now(UTC)
    record(session, PlatformAction.SIGN_IN, email, provider.id)
    session.commit()
    response = RedirectResponse(_console("/"), status_code=303)
    issue_session(response, email, user.name, provider.id, user.role)
    return response


@ROUTER.post("/logout")
def logout() -> RedirectResponse:
    response = RedirectResponse(_console(SIGNIN_PAGE), status_code=303)
    end_session(response)
    return response
