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


class AddressRole(StrEnum):
    """Whose address a matching address is, judged from the words around it (stored in candidate features)."""

    SUBJECT = "SUBJECT"  # the file name, the folder, or a label such as "Premises:" says it is the property
    UNLABELLED = "UNLABELLED"  # in the text, but nothing says what it is
    OTHER_PARTY = "OTHER_PARTY"  # a landlord, tenant, mailing or comparable address: not the subject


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
    OIDC = "OIDC"  # any other OpenID Connect directory: Okta, Auth0, Ping, Keycloak
    SAML = "SAML"  # any SAML 2.0 directory


# The other ways in, neither of them a directory: the installer's one-time link, and the demo accounts.
SETUP_PROVIDER, DEMO_PROVIDER = "SETUP", "DEMO"


class SecondFactorPolicy(StrEnum):
    """Who must prove a second factor, in the directory or with a code here."""

    OFF = "OFF"
    ADMINS = "ADMINS"
    EVERYONE = "EVERYONE"


class TokenScope(StrEnum):
    """What a machine's token opens. One token never opens both."""

    MCP = "MCP"
    SCIM = "SCIM"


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
    SESSIONS_ENDED = "SESSIONS_ENDED"
    SECOND_FACTOR = "SECOND_FACTOR"
    USER_PROVISIONED = "USER_PROVISIONED"
    ENQUIRY_UPDATED = "ENQUIRY_UPDATED"
    PROPERTY_ADDED = "PROPERTY_ADDED"
    PROPERTY_CHANGED = "PROPERTY_CHANGED"


class Role(StrEnum):
    """What a console user may do. Three on purpose: ADMIN does everything, the other two own one side each."""

    ADMIN = "ADMIN"
    DOCUMENT_MANAGER = "DOCUMENT_MANAGER"  # "Documents team": sources, matching, runs, review, properties
    WEBSITE_EDITOR = "WEBSITE_EDITOR"  # "Website team": website pages, enquiries, properties and their documents


# Roles from earlier versions -> what an existing user becomes. None deactivates the account, because no
# remaining role is read-only and quietly granting changes would widen access (an admin can re-enable them).
RETIRED_ROLES: dict[str, Role | None] = {"REVIEWER": Role.DOCUMENT_MANAGER, "VIEWER": None}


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


class Pipeline(StrEnum):
    """The two things that run on a schedule."""

    DOCUMENTS = "documents"  # collect, read, match, check, catalogue
    LEARNING = "learning"  # retrain the matcher on reviewers' decisions


class RunTrigger(StrEnum):
    SCHEDULE = "SCHEDULE"
    PERSON = "PERSON"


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
    HUMAN_ADD = "HUMAN_ADD"  # filed under one more property
    HUMAN_REMOVE = "HUMAN_REMOVE"  # taken off one of several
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

# The built-in rule matcher. Raise the number when its scoring changes: every decision records it.
RULES_VERSION = "rules-v2"
