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
    state: str | None = None
    zipcode: str
    building_sqft: int
    lot_sqft: int
    year_built: int
    condition: int
    grade: int
    lat: float
    long: float
    full_address: str
    is_listed: bool = True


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


class FiledUnder(BaseModel):
    """A property the document is filed under. More than one when a person said it covers several."""

    property_id: int
    property_code: str
    address: str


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
    top_property_address: str | None = None
    top_property_id: int | None = None
    top_reason: str | None = None
    filed_under: list[FiledUnder] = []  # where it is; the top match is only a suggestion until then
    updated_at: datetime


class AuditOut(Orm):
    document_name: str | None = None
    property_address: str | None = None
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
    model_version: str | None = None
    policy_version: str | None = None


class Lineage(BaseModel):
    """Where a document came from and what happened to it, for the console's journey view."""

    source: str
    source_kind: str
    sha256: str
    stored_in: str | None  # object store kind when it holds the bytes, else None (read from the source)
    object_key: str | None
    model_version: str | None
    policy_version: str | None


class DocumentDetail(BaseModel):
    document: DocumentRow
    rel_path: str
    page_count: int
    text_excerpt: str
    ocr_confidence: float | None = None
    candidates: list[CandidateOut]
    assignment: AssignmentOut | None
    filed_under: list[FiledUnder] = []
    is_spot_check: bool = False
    audit: list[AuditOut]
    lineage: Lineage | None = None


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
