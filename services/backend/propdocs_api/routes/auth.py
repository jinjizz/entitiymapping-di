"""Console sign-in through Microsoft Entra ID or Google Workspace (OpenID Connect, no broker), plus one-click
sign-in as a demo user of each role when ``PDR_DEMO_LOGIN`` is on (local demos only)."""

import secrets
from datetime import UTC, datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from propdocs_api.identity import oidc, setup_link
from propdocs_api.identity.providers import PROVIDERS
from propdocs_api.identity.roles import ROLE_INFO, permissions
from propdocs_api.identity.session import (
    current_session,
    end_session,
    issue_session,
    pending_signin,
    start_signin,
)
from propdocs_api.identity.store import provider_row, provider_secret, record, sign_in_required
from propdocs_core.config import SETTINGS
from propdocs_core.constants import PlatformAction, Role
from propdocs_core.db import get_session
from propdocs_core.models import User

ROUTER = APIRouter(prefix="/api/auth", tags=["auth"])
SIGNIN_PAGE = "/signin"
DEMO_PROVIDER = "DEMO"
DEMO_DOMAIN = "northgate.example"
DEMO_ROLES = tuple(Role)
DEMO_NAMES = {Role.ADMIN: "Alex Admin", Role.DOCUMENT_MANAGER: "Dana Documents", Role.WEBSITE_EDITOR: "Wren Website"}


def _demo_email(role: Role) -> str:
    return f"{role.lower().replace('_', '.')}@{DEMO_DOMAIN}"


def _console(path: str) -> str:
    return f"{SETTINGS.ADMIN_PUBLIC_URL.rstrip('/')}{path}"


def _fail(reason: str) -> RedirectResponse:
    return RedirectResponse(_console(f"{SIGNIN_PAGE}?error={quote(reason)}"), status_code=303)


def _links() -> dict:
    """Where the parts of PropDocs are for a browser, as set in the console."""
    return {"website": SETTINGS.WEBSITE_PUBLIC_URL, "api": SETTINGS.API_PUBLIC_URL,
            "storage": SETTINGS.STORAGE_CONSOLE_URL if SETTINGS.OBJECT_STORE == "s3" else ""}


@ROUTER.get("/providers")
def providers(session: Session = Depends(get_session)) -> dict:
    """What the sign-in page offers. Public: names only, never configuration."""
    enabled = [{"id": pid, "name": p.name} for pid, p in PROVIDERS.items() if provider_row(session, pid).enabled]
    demo = [{"role": r.value, "name": DEMO_NAMES[r], "email": _demo_email(r), **ROLE_INFO[r]} for r in DEMO_ROLES]
    return {"organisation": SETTINGS.ORGANISATION, "links": {"website": SETTINGS.WEBSITE_PUBLIC_URL},
            "providers": enabled, "sign_in_required": sign_in_required(session),
            "demo_roles": demo if SETTINGS.DEMO_LOGIN else []}


@ROUTER.get("/me")
def me(request: Request, session: Session = Depends(get_session)) -> dict:
    """Who is signed in, and what their role may see and change (the console builds its menu from this)."""
    signed_in = current_session(request)
    role = signed_in.get("role") if signed_in else None
    return {"organisation": SETTINGS.ORGANISATION, "links": _links(), "signed_in": bool(signed_in),
            "sign_in_required": sign_in_required(session),
            "user": {"email": signed_in["sub"], "name": signed_in.get("name"), "role": role,
                     "role_label": ROLE_INFO.get(role, {}).get("label", role),
                     "provider": signed_in.get("provider")} if signed_in else None,
            "permissions": permissions(role)}


@ROUTER.post("/demo/{role}")
def demo_login(role: str, session: Session = Depends(get_session)) -> JSONResponse:
    """Signs in as the demo user of a role. Only when PDR_DEMO_LOGIN is on; recorded like any sign-in."""
    if not SETTINGS.DEMO_LOGIN:
        raise HTTPException(404, "demo sign-in is off")
    try:
        chosen = Role(role.upper())
    except ValueError as exc:
        raise HTTPException(404, "unknown role") from exc
    if chosen not in DEMO_ROLES:
        raise HTTPException(404, "unknown role")
    email = _demo_email(chosen)
    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, provider=DEMO_PROVIDER, subject=email, role=chosen, active=True)
        session.add(user)
    if not user.active:
        record(session, PlatformAction.SIGN_IN_DENIED, email, DEMO_PROVIDER, "account deactivated in PropDocs")
        session.commit()
        raise HTTPException(403, "this demo account has been deactivated")
    user.name, user.last_sign_in_at = DEMO_NAMES[chosen], datetime.now(UTC)
    record(session, PlatformAction.SIGN_IN, email, DEMO_PROVIDER, f"role={user.role}")
    session.commit()
    response = JSONResponse({"signed_in": True, "role": user.role})
    issue_session(response, email, user.name, DEMO_PROVIDER, user.role)
    return response


@ROUTER.get("/setup/{token}")
def setup(token: str, session: Session = Depends(get_session)) -> RedirectResponse:
    """Signs in the person installing the platform, once, so they can connect the company directory.

    The link is made on the server (``python -m propdocs_api.cli.setup_link``): having a shell there is the proof."""
    if not setup_link.redeem(session, token):
        record(session, PlatformAction.SIGN_IN_DENIED, setup_link.EMAIL, setup_link.PROVIDER, "setup link not valid")
        session.commit()
        return _fail("this setup link was already used or has expired; create a new one on the server")
    user = session.scalar(select(User).where(User.email == setup_link.EMAIL))
    if user is None:
        user = User(email=setup_link.EMAIL, provider=setup_link.PROVIDER, subject=setup_link.EMAIL, role=Role.ADMIN,
                    active=True)
        session.add(user)
    user.name, user.last_sign_in_at = "Platform setup", datetime.now(UTC)
    record(session, PlatformAction.SIGN_IN, setup_link.EMAIL, setup_link.PROVIDER, "role=ADMIN")
    session.commit()
    response = RedirectResponse(_console("/settings"), status_code=303)
    issue_session(response, setup_link.EMAIL, user.name, setup_link.PROVIDER, Role.ADMIN)
    return response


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
    has_admin = session.scalar(select(func.count()).select_from(User)
                               .where(User.role == "ADMIN", User.provider.not_in((setup_link.PROVIDER, DEMO_PROVIDER))))
    return Role.DOCUMENT_MANAGER if has_admin else Role.ADMIN  # the first person through a directory administers it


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
def logout(request: Request, session: Session = Depends(get_session)) -> RedirectResponse:
    """Ends the session and records the sign-out; the browser lands on the sign-in page."""
    signed_in = current_session(request)
    if signed_in:
        record(session, PlatformAction.SIGN_OUT, str(signed_in["sub"]), signed_in.get("provider"))
        session.commit()
    response = RedirectResponse(_console(f"{SIGNIN_PAGE}?signed_out=1"), status_code=303)
    end_session(response)
    return response
