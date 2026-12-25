"""SCIM 2.0 (RFC 7644): the company directory creates accounts ahead of time and, above all, removes them.

Without it, someone who leaves the company cannot sign in again but keeps their open session until it ends. With it the
directory says so within minutes, and every session of that person ends at once.

Only people, not groups: which of the three roles somebody has is decided here, by an administrator. ``DELETE`` takes
access away but keeps the account, because decisions in the history carry its name; that is also what lets a directory
that finds the person again switch them back on. Every call needs a token with the "directory" purpose.
"""

import re
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from propdocs_api.identity import accounts
from propdocs_api.identity.client import limit_sign_in
from propdocs_api.identity.session import end_sessions
from propdocs_api.identity.store import record
from propdocs_api.identity.tokens import bearer, token_is_live
from propdocs_core.constants import PlatformAction, Role, TokenScope
from propdocs_core.db import get_session
from propdocs_core.models import User

SCIM_PATH = "/scim/v2"
PROVIDER, ACTOR = "SCIM", "directory (SCIM)"
USER_SCHEMA = "urn:ietf:params:scim:schemas:core:2.0:User"
LIST_SCHEMA = "urn:ietf:params:scim:api:messages:2.0:ListResponse"
ERROR_SCHEMA = "urn:ietf:params:scim:api:messages:2.0:Error"
MEDIA_TYPE = "application/scim+json"
MAX_RESULTS = 200
_FILTER = re.compile(r'^\s*(userName|externalId|emails\.value)\s+eq\s+"([^"]*)"\s*$', re.I)
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ScimError(Exception):
    """An error in the shape SCIM clients read."""

    def __init__(self, status: int, detail: str, kind: str | None = None) -> None:
        super().__init__(detail)
        self.status, self.detail, self.kind = status, detail, kind


class ScimResponse(JSONResponse):
    media_type = MEDIA_TYPE


def require_directory(request: Request) -> None:
    """The caller must hold a live token made for the directory; tokens for AI tools do not work here."""
    if not token_is_live(bearer(request.headers.get("authorization", "")), TokenScope.SCIM):
        raise ScimError(401, "a valid directory token is required (Settings, Sign-in, People)")


ROUTER = APIRouter(tags=["scim"], default_response_class=ScimResponse,
                   dependencies=[Depends(limit_sign_in), Depends(require_directory)])


class Name(BaseModel):
    formatted: str | None = None
    givenName: str | None = None  # noqa: N815 - SCIM's own spelling
    familyName: str | None = None  # noqa: N815


class UserBody(BaseModel):
    model_config = ConfigDict(extra="ignore")
    userName: str = Field(min_length=3, max_length=200)  # noqa: N815
    externalId: str | None = Field(None, max_length=200)  # noqa: N815
    displayName: str | None = Field(None, max_length=200)  # noqa: N815
    name: Name | None = None
    active: bool = True

    def full_name(self) -> str | None:
        parts = [self.name.givenName, self.name.familyName] if self.name else []
        return self.displayName or (self.name.formatted if self.name else None) or " ".join(filter(None, parts)) or None


class Operation(BaseModel):
    op: str
    path: str | None = None
    value: Any = None


class PatchBody(BaseModel):
    Operations: list[Operation] = Field(max_length=50)


def _view(user: User) -> dict:
    body = {"schemas": [USER_SCHEMA], "id": str(user.id), "userName": user.email, "active": user.active,
            "displayName": user.name or user.email, "emails": [{"value": user.email, "primary": True, "type": "work"}],
            "meta": {"resourceType": "User", "created": user.created_at.isoformat(),
                     "location": f"{SCIM_PATH}/Users/{user.id}"}}
    return {**body, "externalId": user.external_id} if user.external_id else body


def _get(session: Session, user_id: str) -> User:
    user = session.get(User, int(user_id), with_for_update=True) if user_id.isdecimal() and len(user_id) < 10 else None
    if user is None or user.provider in accounts.NOT_REAL_PEOPLE:
        raise ScimError(404, "no such user")
    return user


def _address(value: str) -> str:
    email = value.strip().lower()
    if not _EMAIL.match(email) or len(email) > 200:
        raise ScimError(400, "userName must be an email address", "invalidValue")
    return email


def _truth(value: Any) -> bool:
    """Microsoft Entra sends "False" as text, others send a boolean."""
    if isinstance(value, bool):
        return value
    if str(value).lower() in ("true", "false"):
        return str(value).lower() == "true"
    raise ScimError(400, "active must be true or false", "invalidValue")


def _set_active(session: Session, user: User, active: bool) -> None:
    if user.active and not active:
        end_sessions(session, user.id)
    user.active = active


def _save(session: Session, user: User, what: str) -> dict:
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise ScimError(409, "another account has this userName", "uniqueness") from exc
    record(session, PlatformAction.USER_PROVISIONED, ACTOR, user.email, f"{what}, active={user.active}")
    session.commit()
    return _view(user)


@ROUTER.get("/Users")
def list_users(filter: str = "", startIndex: int = Query(1, ge=1),  # noqa: A002, N803 - SCIM's own parameter names
               count: int = Query(100, ge=0), session: Session = Depends(get_session)) -> ScimResponse:
    """Find people. Directories ask ``userName eq "…"`` before they create anyone."""
    stmt = select(User).where(User.provider.not_in(accounts.NOT_REAL_PEOPLE))
    if filter:
        match = _FILTER.match(filter)
        if not match:
            raise ScimError(400, "only userName, externalId and emails.value with eq can be filtered", "invalidFilter")
        by_external = match[1].lower() == "externalid"
        stmt = stmt.where(User.external_id == match[2] if by_external else User.email == match[2].lower())
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(stmt.order_by(User.id).offset(startIndex - 1).limit(min(count, MAX_RESULTS))).all()
    return ScimResponse({"schemas": [LIST_SCHEMA], "totalResults": total, "startIndex": startIndex,
                         "itemsPerPage": len(rows), "Resources": [_view(u) for u in rows]})


@ROUTER.get("/Users/{user_id}")
def read_user(user_id: str, session: Session = Depends(get_session)) -> ScimResponse:
    """One person."""
    return ScimResponse(_view(_get(session, user_id)))


@ROUTER.post("/Users")
def create_user(body: UserBody, session: Session = Depends(get_session)) -> ScimResponse:
    """Prepare an account; the person starts in the documents team until an administrator says otherwise."""
    email = _address(body.userName)
    if accounts.find(session, email):
        raise ScimError(409, "another account has this userName", "uniqueness")
    user = User(email=email, name=body.full_name(), provider=PROVIDER, subject=body.externalId or email,
                external_id=body.externalId, role=Role.DOCUMENT_MANAGER, active=body.active)
    session.add(user)
    return ScimResponse(_save(session, user, "created"), 201)


@ROUTER.put("/Users/{user_id}")
def replace_user(user_id: str, body: UserBody, session: Session = Depends(get_session)) -> ScimResponse:
    """Everything the directory knows about a person, at once."""
    user = _get(session, user_id)
    user.email, user.name = _address(body.userName), body.full_name() or user.name
    user.external_id = body.externalId or user.external_id
    _set_active(session, user, body.active)
    return ScimResponse(_save(session, user, "updated"))


@ROUTER.patch("/Users/{user_id}")
def change_user(user_id: str, body: PatchBody, session: Session = Depends(get_session)) -> ScimResponse:
    """Single changes: ``{"path": "active", "value": false}``, or an object of them without a path. Attributes that
    PropDocs does not keep (phone, department) are accepted and ignored, as the standard allows."""
    user = _get(session, user_id)
    for operation in body.Operations:
        if operation.op.lower() not in ("add", "replace", "remove"):
            raise ScimError(400, "unknown operation", "invalidSyntax")
        if operation.op.lower() == "remove":
            continue
        changes = {operation.path: operation.value} if operation.path else operation.value
        if not isinstance(changes, dict):
            raise ScimError(400, "an operation without a path needs an object", "invalidSyntax")
        for path, value in changes.items():
            match path.lower():
                case "active":
                    _set_active(session, user, _truth(value))
                case "username":
                    user.email = _address(str(value))
                case "displayname" | "name.formatted":
                    user.name = str(value)[:200]
                case "externalid":
                    user.external_id = str(value)[:200]
    return ScimResponse(_save(session, user, "updated"))


@ROUTER.delete("/Users/{user_id}", status_code=204)
def remove_user(user_id: str, session: Session = Depends(get_session)) -> Response:
    """Take access away and end every session. The account stays, for the history."""
    user = _get(session, user_id)
    _set_active(session, user, False)
    _save(session, user, "removed by the directory")
    return Response(status_code=204)


@ROUTER.get("/ServiceProviderConfig")
def service_provider_config() -> ScimResponse:
    """What this server can do, for directories that ask first."""
    no = {"supported": False}
    return ScimResponse({
        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:ServiceProviderConfig"], "patch": {"supported": True},
        "bulk": {**no, "maxOperations": 0, "maxPayloadSize": 0}, "filter": {"supported": True,
                                                                            "maxResults": MAX_RESULTS},
        "changePassword": no, "sort": no, "etag": no,
        "authenticationSchemes": [{"type": "oauthbearertoken", "name": "Bearer token",
                                   "description": "A directory token from Settings, Sign-in, People"}]})


@ROUTER.get("/ResourceTypes")
def resource_types() -> ScimResponse:
    """People only."""
    user = {"schemas": ["urn:ietf:params:scim:schemas:core:2.0:ResourceType"], "id": "User", "name": "User",
            "endpoint": "/Users", "schema": USER_SCHEMA}
    return ScimResponse({"schemas": [LIST_SCHEMA], "totalResults": 1, "startIndex": 1, "itemsPerPage": 1,
                         "Resources": [user]})


def _answer(status: int, detail: str, kind: str | None = None) -> ScimResponse:
    body = {"schemas": [ERROR_SCHEMA], "status": str(status), "detail": detail}
    return ScimResponse({**body, "scimType": kind} if kind else body, status)


def install(app: FastAPI) -> None:
    """Mount SCIM as its own application, so its errors have SCIM's shape and the console's keep theirs."""
    scim = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    scim.include_router(ROUTER)

    @scim.exception_handler(ScimError)
    def _on_error(_: Request, exc: ScimError) -> ScimResponse:
        return _answer(exc.status, exc.detail, exc.kind)

    @scim.exception_handler(RequestValidationError)
    def _on_invalid(_: Request, exc: RequestValidationError) -> ScimResponse:
        fields = ", ".join(".".join(map(str, e["loc"][1:])) for e in exc.errors())
        return _answer(400, f"not valid: {fields}", "invalidValue")

    app.mount(SCIM_PATH, scim)
