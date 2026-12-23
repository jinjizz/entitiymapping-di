"""Settings, Configuration: what used to need an edit of ``.env`` and a restart. Administrators only."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_api.identity.session import require_admin
from propdocs_api.identity.store import REQUIRE_SIGN_IN, record, set_flag
from propdocs_api.services import airflow, environment_checks
from propdocs_core import environment
from propdocs_core.constants import PlatformAction, Role
from propdocs_core.db import get_session
from propdocs_core.models import EngineHeartbeat, IdentityProvider, User

ROUTER = APIRouter(prefix="/api/admin/environment", tags=["admin-environment"])
GROUPS = {g.key: g for g in environment.GROUPS}
DEMO_PROVIDER = "DEMO"


class GroupIn(BaseModel):
    values: dict[str, str | bool | None]  # None takes the installed value back
    force: bool = False  # save although the check failed


def _languages(session: Session) -> list[str]:
    """What the engine that was seen last can read."""
    seen = session.scalar(select(EngineHeartbeat.ocr_languages).order_by(EngineHeartbeat.last_seen_at.desc()).limit(1))
    return seen.split("+") if seen else []


def _draft(session: Session, group: str, body: GroupIn) -> dict[str, str]:
    if group not in GROUPS:
        raise HTTPException(404, "unknown group")
    allowed = {v.key for v in GROUPS[group].variables}
    if stray := sorted(body.values.keys() - allowed):
        raise HTTPException(422, f"{', '.join(stray)} does not belong to {GROUPS[group].title}")
    try:
        return environment.draft(session, body.values)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def _leave_demo(session: Session, actor: str) -> None:
    """Switching the demo accounts off must leave a way in, and must not leave the console open to everyone."""
    enabled = session.scalar(select(IdentityProvider.provider).where(IdentityProvider.enabled.is_(True)).limit(1))
    admin = session.scalar(select(User.id).where(User.role == Role.ADMIN, User.active.is_(True),
                                                 User.provider != DEMO_PROVIDER).limit(1))
    if enabled is None or admin is None:
        raise HTTPException(409, "Nobody could sign in any more. Connect Microsoft or Google under Sign-in, sign in "
                                 "with it once and make that person an administrator; then switch this off.")
    set_flag(session, REQUIRE_SIGN_IN, True, actor)


@ROUTER.get("")
def get_environment(session: Session = Depends(get_session), _: str = Depends(require_admin)) -> dict:
    """Every value with where it comes from. Secrets only as a masked hint."""
    return environment.describe(session, _languages(session))


@ROUTER.post("/{group}/test")
def test_group(group: str, body: GroupIn, session: Session = Depends(get_session),
               _: str = Depends(require_admin)) -> dict:
    """Try the values without saving them."""
    values = _draft(session, group, body)
    if not GROUPS[group].testable:
        raise HTTPException(404, "nothing to test here")
    return environment_checks.check(group, values)


@ROUTER.put("/{group}")
def save_group(group: str, body: GroupIn, session: Session = Depends(get_session),
               actor: str = Depends(require_admin)) -> dict:
    """Test, then save. A failed test saves nothing unless ``force`` is set: the old configuration keeps working."""
    values = _draft(session, group, body)
    result = environment_checks.check(group, values) if GROUPS[group].testable else None
    if result and not result["ok"] and not body.force:
        return {"saved": False, "test": result, **environment.describe(session, _languages(session))}
    if body.values and "DEMO_LOGIN" in body.values and values["DEMO_LOGIN"] == "false":
        _leave_demo(session, actor)
    changed = environment.save(session, body.values, actor)
    record(session, PlatformAction.SETTINGS_UPDATED, actor, GROUPS[group].title, ", ".join(changed))  # never values
    session.commit()
    airflow.forget()
    return {"saved": True, "test": result, **environment.describe(session, _languages(session))}
