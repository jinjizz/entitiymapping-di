from datetime import datetime

from pydantic import BaseModel, Field

from propdocs_api.schemas.common import Orm


class PropertyOut(Orm):
    id: int
    pin: str
    property_code: str
    street_number: str
    street_name: str
    city: str
    zipcode: str
    building_sqft: int
    lot_sqft: int
    year_built: int
    condition: int
    grade: int
    lat: float
    long: float
    full_address: str


class ListingCard(PropertyOut):
    published_documents: int


class PublishedDocOut(BaseModel):
    id: int
    file_name: str
    doc_type: str
    page_count: int
    size_bytes: int


class ListingDetail(BaseModel):
    property: PropertyOut
    documents: list[PublishedDocOut]


class CandidateOut(Orm):
    property_id: int
    rank: int
    score: float
    reason: str
    features: dict
    property_code: str | None = None
    address: str | None = None


class AssignmentOut(Orm):
    property_id: int
    method: str
    score: float | None
    is_human_verified: bool
    is_published: bool


class DocumentRow(Orm):
    id: int
    source_name: str
    folder: str
    file_name: str
    doc_type: str
    status: str
    error_code: str | None
    top_score: float | None
    top_property_code: str | None = None
    top_reason: str | None = None
    updated_at: datetime


class AuditOut(Orm):
    id: int
    document_id: int
    action: str
    actor: str
    method: str
    from_status: str | None
    to_status: str | None
    from_property_id: int | None
    to_property_id: int | None
    score: float | None
    note: str | None
    created_at: datetime


class DocumentDetail(BaseModel):
    document: DocumentRow
    rel_path: str
    page_count: int
    text_excerpt: str
    candidates: list[CandidateOut]
    assignment: AssignmentOut | None
    audit: list[AuditOut]


class AssignIn(BaseModel):
    property_id: int | None = Field(None, description="omit to approve the top candidate")
    actor: str = "reviewer@demo"


class BulkIn(BaseModel):
    document_ids: list[int] = Field(min_length=1, max_length=500)
    action: str = Field(pattern="^(APPROVE|DISCARD)$")
    actor: str = "reviewer@demo"


class DiscardIn(BaseModel):
    actor: str = "reviewer@demo"
    reason: str | None = None


class JobOut(Orm):
    id: int
    kind: str
    status: str
    total: int
    done: int
    errors: int
    message: str | None
    created_at: datetime
    finished_at: datetime | None
    result: dict | None = None
