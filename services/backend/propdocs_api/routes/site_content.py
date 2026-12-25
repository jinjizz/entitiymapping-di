"""Website content: public read of what is live; editor draft, publish, history and restore."""

from datetime import UTC, datetime
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_api.identity.session import console_actor
from propdocs_api.identity.store import record
from propdocs_api.services.answers import public_answer
from propdocs_api.site.definitions import PHOTO_LIBRARY, PLACEHOLDERS, ContentError, validate
from propdocs_api.site.pages import PAGES
from propdocs_core.config import SETTINGS
from propdocs_core.constants import PlatformAction
from propdocs_core.db import get_public_session, get_session
from propdocs_core.models import SiteContent, SiteRevision

PUBLIC = APIRouter(prefix="/api/listings/site", tags=["site"])
ADMIN = APIRouter(prefix="/api/admin/site", tags=["admin-site"])
REVISIONS_SHOWN = 20


def _row(session: Session, page_id: str) -> SiteContent:
    if page_id not in PAGES:
        raise HTTPException(404, "unknown page")
    row = session.get(SiteContent, page_id)
    if row is None:
        defaults = PAGES[page_id]["defaults"]
        row = SiteContent(page_id=page_id, draft=defaults, published=defaults, version=0)
        session.add(row)
        session.flush()
    return row


def _merged(page_id: str, content: dict) -> dict:
    """Content over defaults, so a field added to a definition later still renders."""
    defaults = PAGES[page_id]["defaults"]
    return {sid: {**defaults.get(sid, {}), **(content.get(sid) or {})} for sid in defaults}


@PUBLIC.get("")
def public_content(request: Request, session: Session = Depends(get_public_session)) -> Response:
    """Every page's live content in one response; the website caches it."""
    def compute() -> dict:
        live = dict(session.execute(select(SiteContent.page_id, SiteContent.published)).all())  # never the draft
        return {pid: _merged(pid, live.get(pid) or {}) for pid in PAGES}

    return public_answer(request, "site", compute)


@PUBLIC.get("/console")
def console_address(response: Response) -> dict:
    """Where the console and the website are, for the website editor's live preview: only the console may show the site
    in a frame, and the console shows nothing but the site.

    Both nginx servers copy the headers into their security policy (services/*/nginx.conf)."""
    parts, site = urlsplit(SETTINGS.ADMIN_PUBLIC_URL), urlsplit(SETTINGS.WEBSITE_PUBLIC_URL)
    origin = f"{parts.scheme}://{parts.netloc}"
    response.headers["X-Console-Origin"] = origin
    response.headers["X-Website-Origin"] = f"{site.scheme}://{site.netloc}"
    return {"origin": origin}


@ADMIN.get("/library")
def library() -> dict:
    """What editors may pick from: the photo library and the placeholders the website fills in."""
    return {"photos": PHOTO_LIBRARY, "placeholders": [{"token": k, "label": v} for k, v in PLACEHOLDERS.items()]}


@ADMIN.get("")
def pages(session: Session = Depends(get_session), _: str = Depends(console_actor)) -> list[dict]:
    out = []
    for pid, page in PAGES.items():
        row = _row(session, pid)
        out.append({"id": pid, "label": page["label"], "path": page["path"], "sections": page["sections"],
                    "draft": _merged(pid, row.draft), "published": _merged(pid, row.published),
                    "has_unpublished": row.draft != row.published, "version": row.version,
                    "updated_by": row.updated_by, "updated_at": row.updated_at, "published_at": row.published_at})
    session.commit()
    return out


@ADMIN.put("/{page_id}/draft")
def save_draft(page_id: str, content: dict, session: Session = Depends(get_session),
               actor: str = Depends(console_actor)) -> dict:
    row = _row(session, page_id)
    try:
        row.draft = validate(page_id, content)
    except ContentError as exc:
        raise HTTPException(422, str(exc)) from exc
    row.updated_by = actor or "editor@console"
    record(session, PlatformAction.SITE_DRAFT_SAVED, row.updated_by, page_id)
    session.commit()
    return {"saved": True, "has_unpublished": row.draft != row.published}


@ADMIN.post("/{page_id}/publish")
def publish(page_id: str, session: Session = Depends(get_session), actor: str = Depends(console_actor)) -> dict:
    row = _row(session, page_id)
    who = actor or "editor@console"
    row.published, row.version, row.published_at = row.draft, row.version + 1, datetime.now(UTC)
    session.add(SiteRevision(page_id=page_id, version=row.version, content=row.draft, actor=who))
    record(session, PlatformAction.SITE_PUBLISHED, who, page_id, f"version {row.version}")
    session.commit()
    return {"published": True, "version": row.version}


@ADMIN.post("/{page_id}/discard")
def discard_draft(page_id: str, session: Session = Depends(get_session), _: str = Depends(console_actor)) -> dict:
    row = _row(session, page_id)
    row.draft = row.published
    session.commit()
    return {"discarded": True}


@ADMIN.get("/{page_id}/revisions")
def revisions(page_id: str, session: Session = Depends(get_session), _: str = Depends(console_actor)) -> list[dict]:
    stmt = (select(SiteRevision).where(SiteRevision.page_id == page_id)
            .order_by(SiteRevision.version.desc()).limit(REVISIONS_SHOWN))
    return [{"id": r.id, "version": r.version, "actor": r.actor, "created_at": r.created_at}
            for r in session.scalars(stmt)]


@ADMIN.post("/{page_id}/revisions/{revision_id}/restore")
def restore(page_id: str, revision_id: int, session: Session = Depends(get_session),
            actor: str = Depends(console_actor)) -> dict:
    """Loads an old version into the draft; publishing it is a separate, deliberate step."""
    revision = session.get(SiteRevision, revision_id)
    if revision is None or revision.page_id != page_id:
        raise HTTPException(404, "unknown revision")
    row = _row(session, page_id)
    row.draft = _merged(page_id, revision.content)
    record(session, PlatformAction.SITE_RESTORED, actor or "editor@console", page_id, f"version {revision.version}")
    session.commit()
    return {"restored": revision.version}
