"""Console sign-in: what the sign-in page offers, who is signed in, the second step, and signing out.

Signing in through the company directory is in ``auth_directory``. The one-click demo accounts work only while
``PDR_DEMO_LOGIN`` is on, for trying PropDocs out."""

from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from propdocs_api.identity import accounts, second_factor, setup_link
from propdocs_api.identity.client import limit_sign_in
from propdocs_api.identity.providers import PROVIDERS
from propdocs_api.identity.roles import ROLE_INFO, permissions
from propdocs_api.identity.session import (
    any_session,
    current_session,
    end_session,
    end_sessions,
    issue_session,
    renew_token,
)
from propdocs_api.identity.store import provider_row, record, sign_in_required
from propdocs_core.config import SETTINGS
from propdocs_core.constants import PlatformAction, Role
from propdocs_core.crypto import SecretUnreadableError
from propdocs_core.db import get_session
from propdocs_core.models import User

ROUTER = APIRouter(prefix="/api/auth", tags=["auth"])
SIGNIN_PAGE = "/signin"
DEMO_DOMAIN = "northgate.example"
DEMO_ROLES = tuple(Role)
DEMO_NAMES = {Role.ADMIN: "Alex Admin", Role.DOCUMENT_MANAGER: "Dana Documents", Role.WEBSITE_EDITOR: "Wren Website"}


class CodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=40)


def _demo_email(role: Role) -> str:
    return f"{role.lower().replace('_', '.')}@{DEMO_DOMAIN}"


def console(path: str) -> str:
    """An address inside the console, for a browser."""
    return f"{SETTINGS.ADMIN_PUBLIC_URL.rstrip('/')}{path}"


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
    """Who is signed in, and what their role may see and change (the console builds its menu from this).

    ``second_step`` is set while the person still owes a code; until then they are not signed in."""
    found = any_session(request, session)
    signed_in = current_session(request, session)
    role = signed_in["role"] if signed_in else None
    account = session.get(User, signed_in["user_id"]) if signed_in else None
    return {"organisation": SETTINGS.ORGANISATION, "links": _links(), "signed_in": bool(signed_in),
            "sign_in_required": sign_in_required(session), "second_step": found["second_step"] if found else None,
            "user": {"email": signed_in["sub"], "name": signed_in["name"], "role": role,
                     "role_label": ROLE_INFO.get(role, {}).get("label", role), "provider": signed_in["provider"],
                     "second_factor": bool(account and account.totp_confirmed_at)} if signed_in else None,
            "permissions": permissions(role)}


@ROUTER.post("/demo/{role}", dependencies=[Depends(limit_sign_in)])
def demo_login(role: str, request: Request, session: Session = Depends(get_session)) -> JSONResponse:
    """Signs in as the demo user of a role. Only when PDR_DEMO_LOGIN is on; recorded like any sign-in."""
    if not SETTINGS.DEMO_LOGIN:
        raise HTTPException(404, "demo sign-in is off")
    try:
        chosen = Role(role.upper())
    except ValueError as exc:
        raise HTTPException(404, "unknown role") from exc
    email = _demo_email(chosen)
    try:
        known = accounts.find(session, email)
        user = accounts.admit(session, accounts.DEMO, email, DEMO_NAMES[chosen], email,
                              role=Role(known.role) if known else chosen)
    except accounts.RefusedError as exc:
        raise HTTPException(403, "this demo account has been deactivated") from exc
    response = JSONResponse({"signed_in": True, "role": user.role})
    issue_session(session, request, response, user, accounts.DEMO)
    return response


@ROUTER.get("/setup/{token}", dependencies=[Depends(limit_sign_in)])
def setup(token: str, request: Request, session: Session = Depends(get_session)) -> RedirectResponse:
    """Signs in the person installing the platform, once, so they can connect the company directory.

    The link is made on the server (``python -m propdocs_api.cli.setup_link``): having a shell there is the proof."""
    try:
        if not setup_link.redeem(session, token):
            accounts.refuse(session, setup_link.PROVIDER, setup_link.EMAIL, "setup link not valid",
                            "this setup link was already used or has expired; create a new one on the server")
        user = accounts.admit(session, setup_link.PROVIDER, setup_link.EMAIL, "Platform setup", setup_link.EMAIL,
                              role=Role.ADMIN)
    except accounts.RefusedError as exc:
        return sign_in_failed(str(exc))
    response = RedirectResponse(console("/settings"), status_code=303)
    issue_session(session, request, response, user, setup_link.PROVIDER)
    return response


def sign_in_failed(reason: str) -> RedirectResponse:
    """Back to the sign-in page, with the reason in words."""
    return RedirectResponse(console(f"{SIGNIN_PAGE}?error={quote(reason[:300])}"), status_code=303)


@ROUTER.post("/second-step/begin", dependencies=[Depends(limit_sign_in)])
def begin_second_step(request: Request, session: Session = Depends(get_session)) -> dict:
    """Start setting up an authenticator app: the secret as a QR code and as text, for this one time."""
    found = any_session(request, session)
    if not found:
        raise HTTPException(401, "sign in first")
    user = session.get(User, found["user_id"], with_for_update=True, populate_existing=True)
    try:
        answer = second_factor.begin(user)
    except second_factor.SecondFactorError as exc:
        raise HTTPException(409, str(exc)) from exc
    session.commit()
    return answer


@ROUTER.post("/second-step", dependencies=[Depends(limit_sign_in)])
def second_step(body: CodeIn, request: Request, session: Session = Depends(get_session)) -> JSONResponse:
    """Check a code. The first correct one confirms the app and answers with the recovery codes, once."""
    found = any_session(request, session)
    if not found:
        raise HTTPException(401, "your sign-in expired; start again")
    try:
        proof, recovery = second_factor.check(session, found["user_id"], body.code)
    except second_factor.SecondFactorError as exc:
        session.rollback()
        record(session, PlatformAction.SIGN_IN_DENIED, found["sub"], found["provider"], "second step: wrong code")
        session.commit()
        raise HTTPException(422, str(exc)) from exc
    except SecretUnreadableError as exc:
        raise HTTPException(409, "your authenticator cannot be checked any more; ask an administrator to reset "
                                 "it") from exc
    if recovery:
        record(session, PlatformAction.SECOND_FACTOR, found["sub"], found["sub"], "authenticator app set up")
    elif proof == second_factor.BY_RECOVERY:
        record(session, PlatformAction.SECOND_FACTOR, found["sub"], found["sub"], "used a recovery code")
    response = JSONResponse({"signed_in": True, "recovery_codes": recovery})
    renew_token(session, response, found["sid"], proof)
    session.commit()
    return response


@ROUTER.post("/logout")
def logout(request: Request, everywhere: bool = False, session: Session = Depends(get_session)) -> RedirectResponse:
    """Ends this session, or with ``everywhere`` every session of this person, and lands on the sign-in page."""
    found = any_session(request, session)
    if found:
        ended = end_sessions(session, found["user_id"], None if everywhere else found["sid"])
        record(session, PlatformAction.SIGN_OUT, found["sub"], found["provider"],
               f"everywhere, {ended} sessions" if everywhere else None)
        session.commit()
    response = RedirectResponse(console(f"{SIGNIN_PAGE}?signed_out=1"), status_code=303)
    end_session(response)
    return response
