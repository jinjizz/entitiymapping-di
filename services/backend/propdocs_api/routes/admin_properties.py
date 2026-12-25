"""Properties in the console: add one, edit one, and list the documents attached to it.

Attaching a document is not here on purpose: it is ``POST /api/admin/documents/{id}/assign``, the same human
decision the review queue makes, so the publication rule has a single path.
"""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from propdocs_api.identity.session import console_actor
from propdocs_api.identity.store import record
from propdocs_api.schemas.dto import PropertyOut
from propdocs_api.search import refresh_properties
from propdocs_api.services.answers import IdempotencyKey, answer_once
from propdocs_core.constants import DocStatus, PlatformAction
from propdocs_core.db import get_session
from propdocs_core.models import Assignment, Document, MatchCandidate, Property, Source

ROUTER = APIRouter(prefix="/api/admin/properties", tags=["admin-properties"])

POSTCODE = r"^[A-Za-z0-9 -]*[0-9][A-Za-z0-9 -]*$"  # any country's format; every one of them has a digit
NEW_PIN_BASE = 9_000_000_000  # console-made properties get PINs in their own range, apart from the imported master


class PropertyIn(BaseModel):
    """Fields a person fills in. Location is optional: without it the property sits at its ZIP code's centre."""

    street_number: str = Field(min_length=1, max_length=16)
    street_name: str = Field(min_length=2, max_length=160)
    city: str = Field(min_length=2, max_length=80)
    state: str | None = Field(None, max_length=40)
    zipcode: str = Field(pattern=POSTCODE, min_length=3, max_length=16)
    building_sqft: int = Field(ge=0, le=10_000_000)
    lot_sqft: int = Field(0, ge=0, le=100_000_000)
    year_built: int = Field(ge=1800, le=2100)
    condition: int = Field(3, ge=1, le=5)
    grade: int = Field(7, ge=1, le=13)
    is_listed: bool = True
    property_code: str | None = Field(None, max_length=40)
    lat: float | None = Field(None, ge=-90, le=90)
    long: float | None = Field(None, ge=-180, le=180)


class PropertyEdit(BaseModel):
    """Any subset of ``PropertyIn``; fields left out stay as they are."""

    street_number: str | None = Field(None, min_length=1, max_length=16)
    street_name: str | None = Field(None, min_length=2, max_length=160)
    city: str | None = Field(None, min_length=2, max_length=80)
    state: str | None = Field(None, max_length=40)
    zipcode: str | None = Field(None, pattern=POSTCODE, min_length=3, max_length=16)
    building_sqft: int | None = Field(None, ge=0, le=10_000_000)
    lot_sqft: int | None = Field(None, ge=0, le=100_000_000)
    year_built: int | None = Field(None, ge=1800, le=2100)
    condition: int | None = Field(None, ge=1, le=5)
    grade: int | None = Field(None, ge=1, le=13)
    is_listed: bool | None = None
    lat: float | None = Field(None, ge=-90, le=90)
    long: float | None = Field(None, ge=-180, le=180)


PropertyDetail = PropertyOut  # PropertyOut already carries is_listed


class AttachedDocument(BaseModel):
    id: int
    file_name: str
    doc_type: str
    status: str
    source_name: str
    is_published: bool
    human_verified: bool


def _zip_centre(session: Session, zipcode: str) -> tuple[float, float]:
    lat, long = session.execute(select(func.avg(Property.lat), func.avg(Property.long))
                                .where(Property.zipcode == zipcode)).one()
    if lat is None:
        lat, long = session.execute(select(func.avg(Property.lat), func.avg(Property.long))).one()
    return float(lat or 0.0), float(long or 0.0)


def _get(session: Session, property_id: int) -> Property:
    prop = session.get(Property, property_id)
    if prop is None:
        raise HTTPException(404, "property not found")
    return prop


def _log(session: Session, action: PlatformAction, actor: str, prop: Property, note: str) -> None:
    # AUDIT_LOG is one row per document decision; property changes go to the change log next to other edits.
    record(session, action, actor, f"property {prop.property_code}", note)


@ROUTER.get("/{property_id}", response_model=PropertyDetail)
def get_property(property_id: int, session: Session = Depends(get_session)) -> PropertyDetail:
    """One property with every field the edit form shows."""
    return PropertyDetail.model_validate(_get(session, property_id))


@ROUTER.post("", response_model=PropertyDetail, status_code=201)
def create_property(body: PropertyIn, background: BackgroundTasks, response: Response,
                    idempotency_key: IdempotencyKey = None, session: Session = Depends(get_session),
                    actor: str = Depends(console_actor)) -> dict:
    """Adds a property, once per Idempotency-Key. The next matching run can file documents to it; search picks it up
    straight away."""
    return answer_once(response, idempotency_key, f"property:{actor}", body.model_dump(),
                       lambda: _create(body, background, session, actor))


def _create(body: PropertyIn, background: BackgroundTasks, session: Session, actor: str) -> PropertyDetail:
    # An imported list can use any identifier, so only ten-digit ones in our own range count towards the next.
    ours = [int(p) for p in session.scalars(select(Property.pin).where(Property.pin.like("9" + "_" * 9)))
            if p.isdigit()]
    pin = str(max(ours, default=NEW_PIN_BASE) + 1)
    code = (body.property_code or f"{body.zipcode}-{pin[-6:]}").strip().upper()
    if session.scalar(select(Property.id).where(Property.property_code == code)):
        raise HTTPException(409, f"property code {code} is already used")
    lat, long = (body.lat, body.long) if body.lat is not None and body.long is not None \
        else _zip_centre(session, body.zipcode)
    fields = body.model_dump(exclude={"property_code", "lat", "long"})
    prop = Property(pin=pin, property_code=code, lat=lat, long=long, **fields)
    session.add(prop)
    try:
        session.flush()
    except IntegrityError as exc:  # two people adding one in the same instant
        raise HTTPException(409, "somebody else added a property at the same moment; please try again") from exc
    _log(session, PlatformAction.PROPERTY_ADDED, actor, prop, f"added {prop.full_address}")
    session.commit()
    background.add_task(refresh_properties, [prop.id])
    return PropertyDetail.model_validate(prop)


@ROUTER.patch("/{property_id}", response_model=PropertyDetail)
def edit_property(property_id: int, body: PropertyEdit, background: BackgroundTasks,
                  session: Session = Depends(get_session), actor: str = Depends(console_actor)) -> PropertyDetail:
    """Changes the given fields. Turning ``is_listed`` off takes the property off the website and out of search."""
    prop = _get(session, property_id)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    for name, value in changes.items():
        setattr(prop, name, value)
    if changes:
        _log(session, PlatformAction.PROPERTY_CHANGED, actor, prop, "changed " + ", ".join(sorted(changes)))
        session.commit()
        background.add_task(refresh_properties, [prop.id])
    return PropertyDetail.model_validate(prop)


@ROUTER.get("/{property_id}/documents", response_model=list[AttachedDocument])
def property_documents(property_id: int, session: Session = Depends(get_session)) -> list[AttachedDocument]:
    """Documents filed to this property, public ones first."""
    _get(session, property_id)
    rows = session.execute(
        select(Document, Assignment, Source.name)
        .join(Assignment, Assignment.document_id == Document.id)
        .join(Source, Source.id == Document.source_id)
        .where(Assignment.property_id == property_id)
        .order_by(Assignment.is_published.desc(), Document.file_name)
    ).all()
    return [AttachedDocument(id=d.id, file_name=d.file_name, doc_type=d.doc_type, status=d.status, source_name=name,
                             is_published=a.is_published, human_verified=a.is_human_verified) for d, a, name in rows]


@ROUTER.get("/{property_id}/suggested", response_model=list[AttachedDocument])
def suggested_documents(property_id: int, session: Session = Depends(get_session)) -> list[AttachedDocument]:
    """Documents waiting for a person whose best match is this property, so they can be attached in one click."""
    _get(session, property_id)
    rows = session.execute(
        select(Document, Source.name)
        .join(MatchCandidate, (MatchCandidate.document_id == Document.id) & (MatchCandidate.rank == 1))
        .join(Source, Source.id == Document.source_id)
        .where(MatchCandidate.property_id == property_id,
               Document.status.in_((DocStatus.NEEDS_REVIEW, DocStatus.CONFLICT)))
        .order_by(MatchCandidate.score.desc()).limit(20)
    ).all()
    return [AttachedDocument(id=d.id, file_name=d.file_name, doc_type=d.doc_type, status=d.status, source_name=name,
                             is_published=False, human_verified=False) for d, name in rows]
