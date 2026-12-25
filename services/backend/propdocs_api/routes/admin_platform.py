"""Settings: single sign-on, access control and the configuration log. People and tokens are in ``admin_people``."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_api.identity import oidc
from propdocs_api.identity.providers import PROVIDERS
from propdocs_api.identity.session import current_session, require_admin
from propdocs_api.identity.store import (
    REQUIRE_SIGN_IN,
    provider_row,
    provider_secret,
    record,
    set_flag,
    sign_in_required,
)
from propdocs_api.schemas.common import PageParams
from propdocs_api.services.queries import paginate
from propdocs_core.constants import PlatformAction
from propdocs_core.crypto import SecretUnreadableError, encrypt_secret, mask, using_dev_secret
from propdocs_core.db import get_session
from propdocs_core.models import PlatformEvent

ROUTER = APIRouter(prefix="/api/admin/platform", tags=["admin-platform"])


class ProviderIn(BaseModel):
    enabled: bool = False
    config: dict[str, str] = Field(default_factory=dict)
    secret: str | None = None  # None keeps the stored secret; "" clears it


class AccessIn(BaseModel):
    require_sign_in: bool


def _provider_view(session: Session, pid: str) -> dict:
    provider, row = PROVIDERS[pid], provider_row(session, pid)
    try:
        secret_hint, secret_ok = mask(provider_secret(row)), True
    except SecretUnreadableError:
        secret_hint, secret_ok = "", False
    return {
        "id": pid, "name": provider.name, "docs_url": provider.docs_url, "enabled": row.enabled,
        "redirect_uri": oidc.redirect_uri(provider), "setup_steps": list(provider.setup_steps),
        "fields": [{"key": f.key, "label": f.label, "help": f.help, "placeholder": f.placeholder,
                    "secret": f.secret, "optional": f.optional, "multiline": f.multiline} for f in provider.fields],
        "config": {f.key: row.config.get(f.key, "") for f in provider.fields if not f.secret},
        "secret_hint": secret_hint, "secret_readable": secret_ok, "last_test": row.last_test,
        "updated_by": row.updated_by, "updated_at": row.updated_at,
    }


@ROUTER.get("/identity")
def identity(request: Request, session: Session = Depends(get_session), _: str = Depends(require_admin)) -> dict:
    session.commit()  # persists rows created on first view
    return {"providers": [_provider_view(session, pid) for pid in PROVIDERS],
            "require_sign_in": sign_in_required(session), "dev_secret_key": using_dev_secret(),
            "session": current_session(request, session)}


@ROUTER.put("/identity/{pid}")
def update_identity(pid: str, body: ProviderIn, session: Session = Depends(get_session),
                    actor: str = Depends(require_admin)) -> dict:
    provider = PROVIDERS.get(pid.upper())
    if provider is None:
        raise HTTPException(404, "unknown identity provider")
    row = provider_row(session, provider.id)
    keys = {f.key for f in provider.fields if not f.secret}
    row.config = {k: v.strip() for k, v in body.config.items() if k in keys}
    if body.secret is not None:
        row.secret_encrypted = encrypt_secret(body.secret.strip())
    try:
        has_secret = bool(provider_secret(row))
    except SecretUnreadableError:
        has_secret = False
    problems = provider.config_problems(row.config, has_secret)
    if body.enabled and problems:
        raise HTTPException(422, "; ".join(problems))
    if body.enabled and not (row.last_test or {}).get("ok"):
        raise HTTPException(422, "run Test connection successfully before enabling sign-in")
    if not body.enabled and sign_in_required(session) and not any(
            provider_row(session, other).enabled for other in PROVIDERS if other != provider.id):
        raise HTTPException(409, "turn off 'Require sign-in' before disabling the last directory")
    row.enabled, row.updated_by = body.enabled, actor
    record(session, PlatformAction.SSO_UPDATED, actor, provider.id, "enabled" if body.enabled else "disabled")
    session.commit()
    return _provider_view(session, provider.id)


@ROUTER.post("/identity/{pid}/test")
def test_identity(pid: str, body: ProviderIn, session: Session = Depends(get_session),
                  actor: str = Depends(require_admin)) -> dict:
    """Test the settings in the form (falling back to the stored secret). Changes nothing at the directory."""
    provider = PROVIDERS.get(pid.upper())
    if provider is None:
        raise HTTPException(404, "unknown identity provider")
    row = provider_row(session, provider.id)
    try:
        secret = body.secret.strip() if body.secret else provider_secret(row)
    except SecretUnreadableError:
        secret = ""
    config = {k: v.strip() for k, v in body.config.items()} or row.config
    checks = oidc.test_connection(provider, config, secret)
    ok = all(c.status != "FAIL" for c in checks)
    if config == row.config and (not body.secret or body.secret.strip() == secret):
        row.last_test = {"at": datetime.now(UTC).isoformat(), "ok": ok, "checks": [c.__dict__ for c in checks]}
    record(session, PlatformAction.SSO_TESTED, actor, provider.id, "passed" if ok else "failed")
    session.commit()
    return {"ok": ok, "checks": [c.__dict__ for c in checks]}


@ROUTER.put("/access")
def update_access(body: AccessIn, request: Request, session: Session = Depends(get_session),
                  actor: str = Depends(require_admin)) -> dict:
    if body.require_sign_in:
        signed_in = current_session(request, session)
        if not signed_in or signed_in.get("role") != "ADMIN":
            raise HTTPException(409, "sign in through your directory as an administrator first, so you cannot "
                                     "lock yourself out")
    set_flag(session, REQUIRE_SIGN_IN, body.require_sign_in, actor)
    record(session, PlatformAction.ACCESS_UPDATED, actor, REQUIRE_SIGN_IN, str(body.require_sign_in))
    session.commit()
    return {"require_sign_in": body.require_sign_in}


@ROUTER.get("/events")
def events(action: str | None = None, params: PageParams = Depends(), session: Session = Depends(get_session),
           _: str = Depends(require_admin)) -> dict:
    """Settings and sign-in activity, newest first, one page at a time; optionally one action."""
    stmt = select(PlatformEvent).order_by(PlatformEvent.id.desc())
    if action:
        stmt = stmt.where(PlatformEvent.action == action)
    rows, total = paginate(session, stmt, params)
    items = [{"id": e.id, "action": e.action, "actor": e.actor, "target": e.target, "detail": e.detail,
              "created_at": e.created_at} for (e,) in rows]
    return {"items": items, "total": total, "page": params.page, "page_size": params.page_size}
