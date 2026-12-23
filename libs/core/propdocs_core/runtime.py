"""Settings an administrator can change from the console, without a restart or a deploy.

Only behaviour is editable here: thresholds, batch limits, schedules. Infrastructure (database, storage
endpoints, service URLs) and secrets stay in the environment, because changing them live would cut a service
off from its own data; the console shows them read-only, with secrets reduced to "set" or "not set".

Overrides are one JSON row in APP_SETTINGS. Every service re-applies them onto ``SETTINGS`` at most every
``REFRESH_SECONDS``, so the engine picks a change up on its next job and the API on its next request.
"""

import time
from dataclasses import asdict, dataclass

from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.models import AppSetting

RUNTIME_KEY = "RUNTIME_SETTINGS"
REFRESH_SECONDS = 5.0


@dataclass(frozen=True)
class Tunable:
    key: str
    group: str
    label: str
    help: str
    kind: str  # float | int
    minimum: float
    maximum: float
    step: float
    unit: str = ""  # how the console shows it: "percent" and "minutes" are converted there, anything else is a label


TUNABLES: tuple[Tunable, ...] = (
    Tunable("AUTO_ACCEPT_THRESHOLD", "Matching", "File on its own when this sure",
            "Less sure than this, and a person decides. Once PropDocs has learned from your team it works out its "
            "own value.", "float", 0.5, 1.0, 0.01, "percent"),
    Tunable("REVIEW_THRESHOLD", "Matching", "Suggest a property when this sure",
            "Less sure than this, and the document is set aside as having no match.",
            "float", 0.0, 0.95, 0.01, "percent"),
    Tunable("AMBIGUITY_MARGIN", "Matching", "Too close to call within",
            "When the two best properties are this close, a person decides even if both look strong.",
            "float", 0.0, 0.5, 0.01, "percent"),
    Tunable("TOP_K_CANDIDATES", "Matching", "Properties suggested per document",
            "How many likely properties a reviewer sees for each document.", "int", 1, 10, 1),
    Tunable("SPOT_CHECK_RATE", "Matching", "Double-check this share",
            "Documents it filed on its own, picked at random for a person to check. This is how you know its real "
            "error rate.", "float", 0.0, 1.0, 0.01, "percent"),
    Tunable("MAX_PDF_PAGES", "Reading documents", "Pages read per document",
            "Longer documents are read up to this page; codes and addresses are almost always early.",
            "int", 1, 200, 1, "pages"),
    Tunable("TEXT_EXCERPT_CHARS", "Reading documents", "Characters kept per document",
            "Text kept for matching and for the reviewer's text view.", "int", 4000, 200000, 1000, "letters"),
    Tunable("OCR_MIN_CONFIDENCE", "Reading documents", "Trust a scan when this sure",
            "How sure the scan reader must be of the words. Below this a person decides.", "float", 0, 100, 1, "%"),
    Tunable("OCR_MAX_PAGES", "Reading documents", "Scanned pages read per document",
            "Reading a scanned page takes about a second.", "int", 1, 100, 1, "pages"),
    Tunable("SYNC_INTERVAL_SECONDS", "Runs", "Check sources every",
            "With Airflow, change the schedule there; this is then how often the safety checks expect a run.",
            "int", 0, 86400, 60, "minutes"),
    Tunable("CONNECTOR_TIMEOUT_SECONDS", "Sources", "Wait for a source",
            "How long to wait for SharePoint, Drive or another source before a read counts as failed.",
            "float", 5, 600, 5, "seconds"),
    Tunable("SEARCH_TIMEOUT_SECONDS", "Website", "Wait for search",
            "If search is slower than this, the website answers from the database instead.",
            "float", 0.5, 30, 0.5, "seconds"),
    Tunable("SESSION_HOURS", "Sign-in", "Stay signed in for",
            "After this long people sign in again. Applies to new sign-ins.", "int", 1, 168, 1, "hours"),
)
TUNABLE_BY_KEY = {t.key: t for t in TUNABLES}

INFRASTRUCTURE = (
    ("SCHEDULER", "Who keeps the schedule"),
    ("OBJECT_STORE", "Object storage"),
    ("S3_ENDPOINT", "Object storage endpoint"),
    ("S3_BUCKET", "Object storage bucket"),
    ("CONNECTORS_MCP_URL", "Connectors service"),
    ("SEARCH_SERVICE_URL", "Search service"),
    ("ADMIN_PUBLIC_URL", "Console address"),
)
SECRETS = (("SECRET_KEY", "Encryption key"), ("S3_SECRET_KEY", "Object storage secret"),
           ("SERVICE_TOKEN", "Airflow token"))

_DEFAULTS = {t.key: getattr(SETTINGS, t.key) for t in TUNABLES}
_last_refresh = 0.0


def _row(session: Session) -> dict:
    row = session.get(AppSetting, RUNTIME_KEY)
    return dict(row.value) if row else {}


def validate(key: str, value: object) -> float | int:
    """Coerce and range-check one value. Raises ``ValueError`` with a message fit for the console."""
    tunable = TUNABLE_BY_KEY.get(key)
    if tunable is None:
        raise ValueError(f"{key} cannot be changed from the console")
    try:
        number = float(value) if tunable.kind == "float" else int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{tunable.label}: enter a number") from exc
    if not tunable.minimum <= number <= tunable.maximum:
        raise ValueError(f"{tunable.label}: must be between {tunable.minimum:g} and {tunable.maximum:g}")
    return number


def save(session: Session, changes: dict[str, object], actor: str) -> dict:
    """Validate and store overrides; ``None`` resets a key to its default. Returns the new override map."""
    overrides = _row(session)
    for key, value in changes.items():
        if value is None:
            overrides.pop(key, None)
        else:
            overrides[key] = validate(key, value)
    effective = {**_DEFAULTS, **overrides}
    if effective["REVIEW_THRESHOLD"] >= effective["AUTO_ACCEPT_THRESHOLD"]:
        raise ValueError("'Suggest a property when this sure' must be lower than 'File on its own when this sure'")
    row = session.get(AppSetting, RUNTIME_KEY)
    if row is None:
        session.add(AppSetting(key=RUNTIME_KEY, value=overrides, updated_by=actor))
    else:
        row.value, row.updated_by = overrides, actor
    session.commit()
    apply(session, force=True)
    return overrides


def apply(session: Session, force: bool = False) -> None:
    """Copy stored overrides onto ``SETTINGS`` (defaults for keys without one). Cheap; rate-limited."""
    global _last_refresh
    if not force and time.monotonic() - _last_refresh < REFRESH_SECONDS:
        return
    _last_refresh = time.monotonic()
    effective = {**_DEFAULTS, **_row(session)}
    for key, value in effective.items():
        setattr(SETTINGS, key, value)


def describe(session: Session) -> dict:
    """What the console settings page shows: editable values with defaults, and read-only infrastructure."""
    overrides = _row(session)
    editable = [{**asdict(t), "value": overrides.get(t.key, _DEFAULTS[t.key]), "default": _DEFAULTS[t.key],
                 "overridden": t.key in overrides} for t in TUNABLES]
    readonly = [{"key": k, "label": label, "value": str(getattr(SETTINGS, k)) or "not set"}
                for k, label in INFRASTRUCTURE]
    readonly += [{"key": k, "label": label, "value": "set" if getattr(SETTINGS, k) else "not set"}
                 for k, label in SECRETS]
    return {"editable": editable, "readonly": readonly}
