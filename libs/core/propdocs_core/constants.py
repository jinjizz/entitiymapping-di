"""Shared vocabularies. Values are SCREAMING_SNAKE so they read the same in DB, API and UI."""

from enum import StrEnum


class DocStatus(StrEnum):
    NEW = "NEW"
    EXTRACTED = "EXTRACTED"
    ERROR = "ERROR"
    AUTO_ACCEPTED = "AUTO_ACCEPTED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    CONFLICT = "CONFLICT"
    REJECTED = "REJECTED"
    APPROVED = "APPROVED"
    DISCARDED = "DISCARDED"
    SUPERSEDED = "SUPERSEDED"
    SOURCE_REMOVED = "SOURCE_REMOVED"


class DocType(StrEnum):
    BROCHURE = "BROCHURE"
    FLYER = "FLYER"
    SITE_PLAN = "SITE_PLAN"
    FLOOR_PLAN = "FLOOR_PLAN"
    AERIAL_PHOTO = "AERIAL_PHOTO"
    LEASE = "LEASE"
    RENT_ROLL = "RENT_ROLL"
    TAX_BILL = "TAX_BILL"
    INSPECTION_REPORT = "INSPECTION_REPORT"
    TITLE_REPORT = "TITLE_REPORT"
    SURVEY = "SURVEY"
    ESTOPPEL = "ESTOPPEL"
    UNKNOWN = "UNKNOWN"


class CodeHitKind(StrEnum):
    """How a property code or parcel number was found in a document (stored in candidate features)."""

    EXACT = "CODE_EXACT"
    PARCEL = "PARCEL_EXACT"
    NEAR = "CODE_NEAR"


class MatchMethod(StrEnum):
    AUTO = "AUTO"
    HUMAN = "HUMAN"


class SourceKind(StrEnum):
    LOCAL_FOLDER = "LOCAL_FOLDER"
    SHAREPOINT = "SHAREPOINT"
    GOOGLE_DRIVE = "GOOGLE_DRIVE"
    MCP_REMOTE = "MCP_REMOTE"


class IdentityProviderId(StrEnum):
    ENTRA = "ENTRA"
    GOOGLE = "GOOGLE"


class PlatformAction(StrEnum):
    """Configuration changes, recorded in PLATFORM_EVENTS (documents have their own AUDIT_LOG)."""

    SIGN_IN = "SIGN_IN"
    SIGN_IN_DENIED = "SIGN_IN_DENIED"
    SSO_UPDATED = "SSO_UPDATED"
    SSO_TESTED = "SSO_TESTED"
    ACCESS_UPDATED = "ACCESS_UPDATED"
    CONNECTION_CREATED = "CONNECTION_CREATED"
    CONNECTION_UPDATED = "CONNECTION_UPDATED"
    CONNECTION_TESTED = "CONNECTION_TESTED"
    SITE_DRAFT_SAVED = "SITE_DRAFT_SAVED"
    SITE_PUBLISHED = "SITE_PUBLISHED"
    SITE_RESTORED = "SITE_RESTORED"
    MCP_TOKEN_CREATED = "MCP_TOKEN_CREATED"
    MCP_TOKEN_REVOKED = "MCP_TOKEN_REVOKED"
    SETTINGS_UPDATED = "SETTINGS_UPDATED"
    MODEL_TRAINING_STARTED = "MODEL_TRAINING_STARTED"
    MATCHER_CHANGED = "MATCHER_CHANGED"
    SIGN_OUT = "SIGN_OUT"
    ENQUIRY_UPDATED = "ENQUIRY_UPDATED"


class Role(StrEnum):
    """What a console user may do. ADMIN can do everything; the others see only their own work."""

    ADMIN = "ADMIN"
    DOCUMENT_MANAGER = "DOCUMENT_MANAGER"  # sources, connectors, matching, jobs; may also review
    REVIEWER = "REVIEWER"  # decides uncertain matches in the review queue
    WEBSITE_EDITOR = "WEBSITE_EDITOR"  # public website words and photos, website enquiries
    VIEWER = "VIEWER"  # reads the console, changes nothing


class EnquiryStatus(StrEnum):
    NEW = "NEW"
    CONTACTED = "CONTACTED"
    CLOSED = "CLOSED"


class JobKind(StrEnum):
    INGEST = "INGEST"
    RESOLVE = "RESOLVE"
    PIPELINE = "PIPELINE"
    TRAIN = "TRAIN"  # fit a matching model, promote it only if it beats the live one
    QUALITY = "QUALITY"  # data-quality checks over the corpus and the publication rule
    CATALOG = "CATALOG"  # publish datasets, schemas and lineage to the data catalogue


class JobStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class AuditAction(StrEnum):
    AUTO_ACCEPT = "AUTO_ACCEPT"
    ROUTE_REVIEW = "ROUTE_REVIEW"
    ROUTE_REJECT = "ROUTE_REJECT"
    FLAG_CONFLICT = "FLAG_CONFLICT"
    EXTRACT_ERROR = "EXTRACT_ERROR"
    HUMAN_APPROVE = "HUMAN_APPROVE"
    HUMAN_CORRECT = "HUMAN_CORRECT"
    HUMAN_DISCARD = "HUMAN_DISCARD"
    SUPERSEDE = "SUPERSEDE"
    SOURCE_REMOVED = "SOURCE_REMOVED"
    SOURCE_CHANGED = "SOURCE_CHANGED"


# Publish policy: only these types may ever appear on the public listings site.
PUBLIC_DOC_TYPES: frozenset[DocType] = frozenset(
    {DocType.BROCHURE, DocType.FLYER, DocType.SITE_PLAN, DocType.FLOOR_PLAN, DocType.AERIAL_PHOTO}
)

# At most one active document of these types per property; a second one is a CONFLICT.
EXCLUSIVE_DOC_TYPES: frozenset[DocType] = frozenset({DocType.LEASE, DocType.TITLE_REPORT})

# Statuses whose assignment counts as an accepted mapping.
ACCEPTED_STATUSES: frozenset[DocStatus] = frozenset({DocStatus.AUTO_ACCEPTED, DocStatus.APPROVED})

# Statuses a human can still act on.
REVIEWABLE_STATUSES: frozenset[DocStatus] = frozenset(
    {DocStatus.NEEDS_REVIEW, DocStatus.CONFLICT, DocStatus.REJECTED, DocStatus.AUTO_ACCEPTED}
)

ENGINE_ACTOR = "resolver-engine"
