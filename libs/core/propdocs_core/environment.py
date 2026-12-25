"""The installation's configuration, editable from the console: who this is for, and what PropDocs talks to.

An environment variable (``PDR_...``) is the starting value. A value saved in the console wins over it, applies to
every service within seconds, and can be taken back. Secrets are stored encrypted and never leave the server again.

``runtime`` holds the other half: numbers that tune behaviour. What stays outside both is listed in ``FIXED``, each
with the reason, because a service needs it before it can read this table or it protects the table itself.
"""

import logging
import re
import secrets
from dataclasses import dataclass
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.crypto import SecretUnreadableError, decrypt_secret, encrypt_secret
from propdocs_core.models import AppSetting

LOG = logging.getLogger(__name__)
STORE_KEY = "ENVIRONMENT"
MAX_CHARS = 500
MIN_PASSWORD_CHARS = 12


@dataclass(frozen=True)
class Variable:
    """One value people can set. ``kind``: text, url, secret, switch, choice or languages."""

    key: str
    label: str
    help: str = ""
    kind: str = "text"
    choices: tuple[tuple[str, str], ...] = ()
    optional: bool = False
    placeholder: str = ""


@dataclass(frozen=True)
class Group:
    """Values that belong together: shown, tested and saved as one."""

    key: str
    title: str
    help: str
    variables: tuple[Variable, ...]
    testable: bool = False


GROUPS: tuple[Group, ...] = (
    Group("general", "Organisation", "Whose console this is, and where people open it.", (
        Variable("ORGANISATION", "Name", "Shown beside the logo and on the sign-in page."),
        Variable("ADMIN_PUBLIC_URL", "Console address",
                 "Links and company sign-in use it. After a change, update the redirect address at Microsoft or "
                 "Google too.", "url"),
        Variable("WEBSITE_PUBLIC_URL", "Website address", "Where visitors see your properties.", "url"),
        Variable("API_PUBLIC_URL", "API address", "What AI tools connect to.", "url"),
    )),
    Group("schedule", "Runs and Airflow", "How often PropDocs works by itself, and who keeps the time.", (
        Variable("SYNC_INTERVAL_SECONDS", "Check sources", "", "choice", (
            ("300", "Every 5 minutes"), ("900", "Every 15 minutes"), ("1800", "Every 30 minutes"),
            ("3600", "Every hour"), ("21600", "Every 6 hours"), ("86400", "Every night"),
            ("0", "Only when someone presses Run now"))),
        Variable("LEARNING_SCHEDULE", "Learn from decisions", "", "choice", (
            ("daily", "Every night"), ("weekly", "Every week"), ("monthly", "Every month"),
            ("off", "Only when someone presses Learn now"))),
        Variable("SCHEDULER", "Who keeps the time", "Without Airflow the engine does it by itself.", "choice", (
            ("airflow", "Apache Airflow"), ("engine", "The PropDocs engine"))),
        Variable("AIRFLOW_URL", "Airflow address for PropDocs", "How the servers reach it.", "url", optional=True,
                 placeholder="http://airflow:8080"),
        Variable("AIRFLOW_PUBLIC_URL", "Airflow address for people", "For the Open Airflow links.", "url"),
        Variable("AIRFLOW_USER", "Airflow user"),
        Variable("AIRFLOW_PASSWORD", "Airflow password",
                 "The Airflow that comes with PropDocs takes a new one over within half a minute.", "secret",
                 optional=True),
    ), testable=True),
    Group("storage", "Document storage", "Where one copy of every original file is kept. After a change, the next run "
          "copies the files over.", (
              Variable("OBJECT_STORE", "Kind", "", "choice", (
                  ("s3", "MinIO, AWS S3 or any S3 service"), ("local", "A folder on the server"),
                  ("none", "None: read from the sources every time"))),
              Variable("S3_ENDPOINT", "Address", "Host and port, without https://.", placeholder="s3.amazonaws.com"),
              Variable("S3_BUCKET", "Bucket"),
              Variable("S3_REGION", "Region", optional=True, placeholder="ap-south-1"),
              Variable("S3_ACCESS_KEY", "Access key", optional=True),
              Variable("S3_SECRET_KEY", "Secret key",
                       "The storage that came with PropDocs has its own in .env.", "secret", optional=True),
              Variable("S3_SECURE", "Use HTTPS", "On for every service outside this server.", "switch"),
              Variable("STORAGE_CONSOLE_URL", "Its own console", "For the link in System health.", "url",
                       optional=True),
          ), testable=True),
    Group("scans", "Reading scans", "Text is read from scanned pages on your own servers.", (
        Variable("OCR_ENABLED", "Read scanned pages", "Off: every scan waits for a person.", "switch"),
        Variable("OCR_LANGUAGES", "Languages", "Those installed on the engine. More take a rebuild with OCR_PACKAGES.",
                 "languages"),
    )),
    Group("search", "Website search", "Finds properties despite typos. Without it, the database is searched.", (
        Variable("SEARCH_SERVICE_URL", "Search service address", "", "url", optional=True,
                 placeholder="http://search:8100"),
    ), testable=True),
    Group("catalogue", "Data catalogue", "Describes the data for other teams in DataHub, after every run.", (
        Variable("DATAHUB_GMS_URL", "DataHub address", "", "url", optional=True, placeholder="http://datahub-gms:8080"),
        Variable("DATAHUB_TOKEN", "Access token", "", "secret", optional=True),
    ), testable=True),
    Group("security", "Second step at sign-in", "A code from an authenticator app, asked for when the company "
          "directory did not check one itself.", (
              Variable("SECOND_FACTOR", "Who needs it", "People set it up at their next sign-in. For a lost "
                       "phone: recovery codes, or an administrator resets it under Settings, People.", "choice", (
                           ("OFF", "Nobody"), ("ADMINS", "Administrators"), ("EVERYONE", "Everyone"))),
          )),
    Group("demo", "Demo sign-in", "One-click accounts without a password. For trying PropDocs out, never for real "
          "documents.", (
              Variable("DEMO_LOGIN", "Offer demo accounts", "Company sign-in must work before you switch this off.",
                       "switch"),
          )),
)
VARIABLES = {v.key: v for g in GROUPS for v in g.variables}

# A stored secret goes only to the address it was entered for. Whoever changes the address enters it again, so
# nobody can collect a secret they never knew by pointing PropDocs at their own server.
SECRET_FOR = {"AIRFLOW_URL": "AIRFLOW_PASSWORD", "S3_ENDPOINT": "S3_SECRET_KEY", "DATAHUB_GMS_URL": "DATAHUB_TOKEN"}

FIXED: tuple[tuple[str, str, str], ...] = (
    ("ENVIRONMENT", "Mode", "Decides whether the services may start at all."),
    ("DATABASE_URL", "Database", "These settings are stored in it."),
    ("SECRET_KEY", "Encryption key", "It locks every password stored here. Changing it makes them unreadable."),
    ("SERVICE_TOKEN", "Token between services", "Airflow uses it to ask for everything else."),
    ("CONNECTORS_MCP_URL", "Connectors service", "Part of the installation."),
    ("SESSION_COOKIE_SECURE", "Sign-in only over HTTPS", "A wrong value would lock everyone out."),
)
_SECRET_FIXED = {"SECRET_KEY", "SERVICE_TOKEN"}

_INSTALLED = {key: getattr(SETTINGS, key) for key in VARIABLES}
_applied: set[str] = set()  # keys whose value on SETTINGS came from the console


def _stored(session: Session) -> dict[str, str]:
    row = session.get(AppSetting, STORE_KEY)
    return dict(row.value) if row else {}


def _convert(key: str, value: str) -> object:
    """A stored string as the type ``SETTINGS`` has for this key."""
    like = _INSTALLED[key]
    if isinstance(like, bool):
        return value == "true"
    return int(value) if isinstance(like, int) else value


def _text(value: object) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


def _plain(key: str, stored: str) -> str:
    return decrypt_secret(stored) if VARIABLES[key].kind == "secret" else stored


def apply(session: Session) -> None:
    """Copy console values onto ``SETTINGS``; put back the installed value where one was taken away.

    Anything nobody changed in the console is left alone."""
    stored = {k: v for k, v in _stored(session).items() if k in VARIABLES}
    for key in _applied - stored.keys():
        setattr(SETTINGS, key, _INSTALLED[key])
    _applied.intersection_update(stored)
    for key, value in stored.items():
        try:
            setattr(SETTINGS, key, _convert(key, _plain(key, value)))
            _applied.add(key)
        except SecretUnreadableError:
            LOG.warning("%s was stored with another PDR_SECRET_KEY; using the installed value", key)


def _is_url(value: str) -> bool:
    parts = urlsplit(value)
    return parts.scheme in ("http", "https") and bool(parts.hostname) and not parts.username and not parts.query


def validate(key: str, value: object) -> str:
    """The value as it is stored (before encryption). Raises ``ValueError`` with a sentence for the console."""
    variable = VARIABLES.get(key)
    if variable is None:
        raise ValueError(f"{key} cannot be changed from the console")
    text = _text(value).strip()
    if not text and variable.optional:
        return ""
    if not text:
        raise ValueError(f"{variable.label}: fill this in")
    if len(text) > MAX_CHARS or any(ord(c) < 32 for c in text):
        raise ValueError(f"{variable.label}: too long, or it contains a line break")
    if variable.kind == "url":
        text = text.rstrip("/")
        if not _is_url(text):
            raise ValueError(f"{variable.label}: enter a full address such as https://console.example.com")
    if variable.kind == "choice" and text not in dict(variable.choices):
        raise ValueError(f"{variable.label}: choose one of the options")
    if variable.kind == "switch" and text not in ("true", "false"):
        raise ValueError(f"{variable.label}: on or off")
    if variable.kind == "languages" and not re.fullmatch(r"[A-Za-z_]{3,20}(\+[A-Za-z_]{3,20})*", text):
        raise ValueError(f"{variable.label}: choose at least one language")
    if key == "S3_ENDPOINT" and ("/" in text or " " in text):
        raise ValueError(f"{variable.label}: only the host and port, such as s3.amazonaws.com")
    if key == "AIRFLOW_PASSWORD" and len(text) < MIN_PASSWORD_CHARS:
        raise ValueError(f"{variable.label}: at least {MIN_PASSWORD_CHARS} characters")
    return text


def draft(session: Session, changes: dict[str, object]) -> dict[str, str]:
    """Every value as it would be after ``changes`` (None takes the installed value back), in plain text.

    Raises ``ValueError`` for a bad value, a secret about to be sent to a new address, or a setting that would lock
    people out."""
    current = {key: _text(getattr(SETTINGS, key)) for key in VARIABLES}
    clean = {k: _text(_INSTALLED[k]) if v is None and k in VARIABLES else validate(k, v) for k, v in changes.items()}
    after = {**current, **clean}
    for address, secret in SECRET_FOR.items():
        moved = after[address] and after[address] != current[address]
        back = changes.get(address, "") is None and secret not in _stored(session)
        if moved and not back and current[secret] and secret not in changes:
            raise ValueError(f"Enter the {VARIABLES[secret].label.lower()} again: it was stored for the old address")
    if after["SCHEDULER"] == "airflow" and not after["AIRFLOW_URL"]:
        raise ValueError("Airflow needs its address for PropDocs")
    if after["DEMO_LOGIN"] == "true" and SETTINGS.ENVIRONMENT == "production":
        raise ValueError("Demo accounts cannot be switched on in production")
    return after


def save(session: Session, changes: dict[str, object], actor: str) -> list[str]:
    """Store the changes and apply them here at once; the other services follow. Returns what changed, by name.

    The caller has checked them with ``draft`` and commits nothing else of its own before this."""
    after, stored = draft(session, changes), _stored(session)
    for key, value in changes.items():
        if value is None:
            stored.pop(key, None)
        else:
            stored[key] = encrypt_secret(after[key]) if VARIABLES[key].kind == "secret" else after[key]
    row = session.get(AppSetting, STORE_KEY)
    if row is None:
        session.add(AppSetting(key=STORE_KEY, value=stored, updated_by=actor))
    else:
        row.value, row.updated_by = stored, actor
    session.commit()
    apply(session)
    return [VARIABLES[k].label for k in changes]


def ensure_airflow_password(session: Session) -> bool:
    """In production Airflow is never open. When nobody has set a password, make one up and store it.

    Airflow fetches it with the service token, so it appears in no file and no log. Returns whether one was made."""
    if SETTINGS.ENVIRONMENT != "production" or SETTINGS.SCHEDULER != "airflow" or SETTINGS.AIRFLOW_PASSWORD:
        return False
    if _stored(session).get("AIRFLOW_PASSWORD"):
        return False
    save(session, {"AIRFLOW_PASSWORD": secrets.token_urlsafe(24)}, "installation")
    return True


def _view(variable: Variable, stored: dict[str, str], languages: list[str]) -> dict:
    value, readable = _text(getattr(SETTINGS, variable.key)), True
    if variable.kind == "secret" and variable.key in stored:
        try:
            decrypt_secret(stored[variable.key])
        except SecretUnreadableError:
            readable = False
    choices = [{"value": v, "label": label} for v, label in variable.choices]
    if variable.kind == "choice" and value not in dict(variable.choices):
        choices.append({"value": value, "label": f"As installed ({value})"})
    if variable.kind == "languages":
        choices = [{"value": code, "label": code} for code in sorted({*languages, *value.split("+")})]
    return {"key": variable.key, "label": variable.label, "help": variable.help, "kind": variable.kind,
            "choices": choices, "optional": variable.optional, "placeholder": variable.placeholder,
            "value": "" if variable.kind == "secret" else value,
            "hint": "••••••••" if variable.kind == "secret" and value else "", "readable": readable,
            "changed_here": variable.key in stored}


def describe(session: Session, languages: list[str]) -> dict:
    """Everything the console shows. Of a secret only whether there is one, the database without its password."""
    stored, row = _stored(session), session.get(AppSetting, STORE_KEY)
    fixed = []
    for key, label, why in FIXED:
        value = _text(getattr(SETTINGS, key))
        if key in _SECRET_FIXED:
            value = "Set" if value else "Not set"
        elif key == "DATABASE_URL":
            value = re.sub(r"//[^@/]*@", "//", value)
        fixed.append({"key": f"PDR_{key}", "label": label, "value": value or "Not set", "why": why})
    return {"groups": [{"key": g.key, "title": g.title, "help": g.help, "testable": g.testable,
                        "variables": [_view(v, stored, languages) for v in g.variables]} for g in GROUPS],
            "fixed": fixed, "updated_by": row.updated_by if row else None,
            "updated_at": row.updated_at if row else None}
