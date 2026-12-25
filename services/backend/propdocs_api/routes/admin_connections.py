"""Connectors: add a repository from the console, test it, switch it on, see every call made to it.

Credentials are encrypted on arrival and only the connectors service decrypts them; this API asks that
service (over MCP) to test a connection, so the backend never talks to SharePoint or Drive itself.
"""

import json
import re
from datetime import UTC, datetime

import anyio
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from propdocs_api.identity.session import console_actor
from propdocs_api.identity.store import record
from propdocs_api.schemas.common import PageParams
from propdocs_api.services.answers import IdempotencyKey, answer_once
from propdocs_api.services.queries import paginate
from propdocs_core.config import SETTINGS
from propdocs_core.connectors.catalog import CATALOG, NAME_PATTERN, config_problems, secret_field
from propdocs_core.constants import JobKind, PlatformAction
from propdocs_core.crypto import SecretUnreadableError, decrypt_secret, encrypt_secret, hash_token, mask
from propdocs_core.db import get_session
from propdocs_core.jobs import enqueue_job
from propdocs_core.mcp_link import connectors_client
from propdocs_core.models import Connection, ConnectorCall, Document, Source

ROUTER = APIRouter(prefix="/api/admin/connections", tags=["admin-connections"])


def connection_actor(actor: str = Depends(console_actor)) -> str:
    """Who changes connections. Roles are enforced by the router's area guard (administrators, documents team)."""
    return actor or "admin@console"


class ConnectionIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    kind: str
    config: dict[str, str] = Field(default_factory=dict)
    secret: str | None = None


class DiscoverIn(BaseModel):
    url: str = Field(min_length=8, max_length=500)
    token: str = ""


class ConnectionUpdate(BaseModel):
    config: dict[str, str] | None = None
    secret: str | None = None  # None keeps the stored secret
    enabled: bool | None = None


def _mcp(tool: str, arguments: dict) -> dict:
    if not SETTINGS.CONNECTORS_MCP_URL:
        raise HTTPException(503, "connectors service is not configured (PDR_CONNECTORS_MCP_URL)")

    async def run() -> dict:
        async with connectors_client(SETTINGS.CONNECTORS_MCP_URL, 90) as client:
            result = await client.call_tool(tool, arguments)
        text = "".join(getattr(block, "text", "") for block in result.content)
        if result.is_error:
            # The SDK prefixes anticipated failures with "Error executing tool X: "; the admin needs only the reason.
            reason = re.sub(r"^Error executing tool \w+: ", "", text)
            raise HTTPException(502, reason[:240])
        return json.loads(text)

    try:
        return anyio.run(run)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"connectors service unreachable: {exc.__class__.__name__}") from exc


def _view(row: Connection, counts: dict[int, int]) -> dict:
    entry = CATALOG[row.kind]
    try:
        hint = mask(decrypt_secret(row.secret_encrypted))
    except SecretUnreadableError:
        hint = ""
    return {"id": row.id, "name": row.name, "kind": row.kind, "kind_name": entry["name"], "enabled": row.enabled,
            "config": {f["key"]: row.config.get(f["key"], "") for f in entry["fields"] if not f["secret"]},
            "secret_hint": hint, "last_test": row.last_test, "documents": counts.get(row.source_id, 0),
            "created_by": row.created_by, "created_at": row.created_at, "managed": True}


def _counts(session: Session) -> dict[int, int]:
    return dict(session.execute(select(Document.source_id, func.count()).group_by(Document.source_id)).all())


@ROUTER.get("/catalog")
def catalog(_: str = Depends(connection_actor)) -> list[dict]:
    return [{"kind": kind, **entry} for kind, entry in CATALOG.items()]


@ROUTER.get("")
def connections(session: Session = Depends(get_session), _: str = Depends(connection_actor)) -> list[dict]:
    counts, rows = _counts(session), session.scalars(select(Connection).order_by(Connection.id)).all()
    managed = {r.source_id for r in rows}
    builtin = [{"id": None, "name": s.name, "kind": s.kind, "kind_name": "Mounted share (built-in)", "enabled": True,
                "config": {"path": s.root}, "secret_hint": "", "last_test": None, "documents": counts.get(s.id, 0),
                "created_by": "deployment", "created_at": None, "managed": False}
               for s in session.scalars(select(Source).order_by(Source.id)) if s.id not in managed]
    return builtin + [_view(r, counts) for r in rows]


@ROUTER.post("")
def create(body: ConnectionIn, response: Response, idempotency_key: IdempotencyKey = None,
           session: Session = Depends(get_session), actor: str = Depends(connection_actor)) -> dict:
    """Adds a source, switched off until its test passes. Once per Idempotency-Key."""
    asked = {**body.model_dump(), "secret": hash_token(body.secret or "")}
    return answer_once(response, idempotency_key, f"connection:{actor}", asked, lambda: _create(body, session, actor))


def _create(body: ConnectionIn, session: Session, actor: str) -> dict:
    name = body.name.strip()
    if body.kind not in CATALOG:
        raise HTTPException(422, f"unknown connector kind {body.kind}")
    if not re.match(NAME_PATTERN, name):
        raise HTTPException(422, "name: letters, digits, spaces and . _ - & only")
    if session.scalar(select(Source).where(Source.name == name)):
        raise HTTPException(409, f"a source named {name!r} already exists")
    keys = {f["key"] for f in CATALOG[body.kind]["fields"] if not f["secret"]}
    source = Source(name=name, kind=body.kind, root=name)  # the MCP source name the engine asks for
    session.add(source)
    session.flush()
    row = Connection(source_id=source.id, name=name, kind=body.kind, created_by=actor, enabled=False,
                     config={k: v.strip() for k, v in body.config.items() if k in keys},
                     secret_encrypted=encrypt_secret((body.secret or "").strip()))
    session.add(row)
    record(session, PlatformAction.CONNECTION_CREATED, actor, name, body.kind)
    session.commit()
    return _view(row, {})


@ROUTER.put("/{connection_id}")
def update(connection_id: int, body: ConnectionUpdate, session: Session = Depends(get_session),
           actor: str = Depends(connection_actor)) -> dict:
    row = session.get(Connection, connection_id)
    if row is None:
        raise HTTPException(404, "unknown connection")
    if body.config is not None:
        keys = {f["key"] for f in CATALOG[row.kind]["fields"] if not f["secret"]}
        row.config, row.last_test = {k: v.strip() for k, v in body.config.items() if k in keys}, None
    if body.secret is not None and secret_field(row.kind):
        row.secret_encrypted, row.last_test = encrypt_secret(body.secret.strip()), None
    if body.enabled:
        try:
            has_secret = bool(decrypt_secret(row.secret_encrypted))
        except SecretUnreadableError:
            has_secret = False
        problems = config_problems(row.kind, row.config, has_secret)
        if problems:
            raise HTTPException(422, "; ".join(problems))
        if not (row.last_test or {}).get("ok"):
            raise HTTPException(422, "run Test connection successfully before switching it on")
    if body.enabled is not None:
        row.enabled = body.enabled
    record(session, PlatformAction.CONNECTION_UPDATED, actor, row.name,
           "enabled" if row.enabled else "disabled")
    session.commit()
    return _view(row, _counts(session))


@ROUTER.post("/{connection_id}/test")
def test(connection_id: int, session: Session = Depends(get_session), actor: str = Depends(connection_actor)) -> dict:
    row = session.get(Connection, connection_id)
    if row is None:
        raise HTTPException(404, "unknown connection")
    report = _mcp("test_source", {"source": row.name})
    row.last_test = {"at": datetime.now(UTC).isoformat(), **report}
    record(session, PlatformAction.CONNECTION_TESTED, actor, row.name, "passed" if report["ok"] else "failed")
    session.commit()
    return row.last_test


@ROUTER.post("/discover")
def discover(body: DiscoverIn, _: str = Depends(connection_actor)) -> dict:
    """What another MCP server offers, and a suggested mapping. The connectors service makes the call (and
    applies the egress guard): the backend never connects to an administrator-supplied URL."""
    return _mcp("discover_server", {"url": body.url.strip(), "token": body.token.strip()})


@ROUTER.post("/sync")
def sync(actor: str = Depends(connection_actor)) -> dict:
    """Read every enabled source now (the engine also syncs on its schedule)."""
    return {"job_id": enqueue_job(JobKind.PIPELINE, started_by=actor)}


@ROUTER.get("/calls")
def calls(source: str | None = None, params: PageParams = Depends(), session: Session = Depends(get_session),
          _: str = Depends(connection_actor)) -> dict:
    """Every read the connectors made, newest first, one page at a time; optionally one source."""
    stmt = select(ConnectorCall).order_by(ConnectorCall.id.desc())
    if source:
        stmt = stmt.where(ConnectorCall.source == source)
    rows, total = paginate(session, stmt, params)
    items = [{"id": c.id, "tool": c.tool, "source": c.source, "outcome": c.outcome, "detail": c.detail,
              "duration_ms": c.duration_ms, "created_at": c.created_at} for (c,) in rows]
    return {"items": items, "total": total, "page": params.page, "page_size": params.page_size}
