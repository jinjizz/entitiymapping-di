"""Website enquiries: the public contact form posts here; the website team works through them in the console."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from propdocs_api.identity.client import client_address
from propdocs_api.identity.session import console_actor
from propdocs_api.identity.store import record
from propdocs_api.services.answers import IdempotencyKey, answer_once
from propdocs_api.site.definitions import EMAIL
from propdocs_core import cache
from propdocs_core.constants import EnquiryStatus, PlatformAction
from propdocs_core.db import get_public_session, get_session
from propdocs_core.models import Enquiry, Property

PUBLIC = APIRouter(prefix="/api/listings/enquiries", tags=["enquiries"])
ADMIN = APIRouter(prefix="/api/admin/enquiries", tags=["admin-enquiries"])

MAX_PER_WINDOW = 5
WINDOW_SECONDS = 600
PAGE_SIZE = 25


class EnquiryIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=200)
    phone: str | None = Field(None, max_length=40)
    company: str | None = Field(None, max_length=120)
    topic: Literal["LEASING", "TOUR", "DOCUMENTS", "GENERAL"] = "LEASING"
    property_code: str | None = Field(None, max_length=40)
    message: str = Field(min_length=10, max_length=4000)
    website: str = ""  # honeypot: people never see it, form-filling bots do

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        if not EMAIL.match(value.strip()):
            raise ValueError("enter a valid email address")
        return value.strip().lower()


class EnquiryUpdate(BaseModel):
    status: Literal["NEW", "CONTACTED", "CLOSED"] | None = None
    note: str | None = Field(None, max_length=400)


def _out(row: Enquiry) -> dict:
    return {"id": row.id, "name": row.name, "email": row.email, "phone": row.phone, "company": row.company,
            "topic": row.topic, "property_code": row.property_code, "message": row.message, "status": row.status,
            "note": row.note, "handled_by": row.handled_by, "created_at": row.created_at,
            "updated_at": row.updated_at}


@PUBLIC.post("", status_code=201)
def submit(body: EnquiryIn, request: Request, response: Response, idempotency_key: IdempotencyKey = None,
           session: Session = Depends(get_public_session)) -> dict:
    """Stores a contact-form message, once per Idempotency-Key. A filled honeypot is accepted silently and dropped."""
    if body.website:
        return {"received": True}
    return answer_once(response, idempotency_key, "enquiry", body.model_dump(), lambda: _store(body, request, session))


def _store(body: EnquiryIn, request: Request, session: Session) -> dict:
    # Slows floods, not people. Repeats of one message do not count: they never get here.
    if not cache.allow("enquiry", client_address(request), MAX_PER_WINDOW, WINDOW_SECONDS):
        raise HTTPException(429, "too many enquiries from this address; please try again later",
                            headers={"Retry-After": str(WINDOW_SECONDS)})
    code = (body.property_code or "").strip() or None
    if code and session.scalar(select(Property.id).where(Property.property_code == code)) is None:
        code = None  # a stale or mistyped code must not block the message
    session.add(Enquiry(name=body.name.strip(), email=body.email, phone=(body.phone or "").strip() or None,
                        company=(body.company or "").strip() or None, topic=body.topic, property_code=code,
                        message=body.message.strip(), status=EnquiryStatus.NEW))
    session.commit()
    return {"received": True}


@ADMIN.get("")
def list_enquiries(status: str | None = Query(None), page: int = Query(1, ge=1),
                   page_size: int = Query(PAGE_SIZE, ge=5, le=100), session: Session = Depends(get_session)) -> dict:
    """Newest first, one page at a time, optionally one status; with counts per status for the inbox tabs."""
    stmt = select(Enquiry)
    if status:
        stmt = stmt.where(Enquiry.status == status)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(stmt.order_by(Enquiry.created_at.desc(), Enquiry.id.desc())
                           .offset((page - 1) * page_size).limit(page_size))
    counts = dict(session.execute(select(Enquiry.status, func.count()).group_by(Enquiry.status)).all())
    return {"items": [_out(r) for r in rows], "total": total, "page": page, "page_size": page_size,
            "counts": {s.value: counts.get(s.value, 0) for s in EnquiryStatus}}


@ADMIN.patch("/{enquiry_id}")
def update_enquiry(enquiry_id: int, body: EnquiryUpdate, session: Session = Depends(get_session),
                   actor: str = Depends(console_actor)) -> dict:
    """Moves an enquiry along (new → contacted → closed) and keeps a short internal note."""
    row = session.get(Enquiry, enquiry_id)
    if row is None:
        raise HTTPException(404, "unknown enquiry")
    if body.status is not None:
        row.status = body.status
    if body.note is not None:
        row.note = body.note.strip() or None
    row.handled_by = actor or "editor@console"
    record(session, PlatformAction.ENQUIRY_UPDATED, row.handled_by, f"enquiry {row.id}", f"status={row.status}")
    session.commit()
    return _out(row)
