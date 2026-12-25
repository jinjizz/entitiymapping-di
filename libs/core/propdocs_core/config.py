"""Runtime settings shared by every Python service.

Every tunable is a SCREAMING_SNAKE field, overridable with a ``PDR_``-prefixed environment variable
(for example ``PDR_DATABASE_URL``). Many can also be changed in the console, which wins (``environment`` and
``runtime``). Defaults suit local development run from the repository root:
SQLite and generated data under ``./var``. The Docker stack overrides them per service.
"""

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Everything written to disk is below this one folder: containers have a read-only root and mount /data.
VAR_DIR = Path(os.environ.get("PDR_VAR_DIR") or Path.cwd() / "var")


class Settings(BaseSettings):
    """Configuration for the API, the engine and the search service."""

    model_config = SettingsConfigDict(env_prefix="PDR_", env_file=".env", extra="ignore")

    # Storage
    DATABASE_URL: str = f"sqlite:///{(VAR_DIR / 'propdocs.db').as_posix()}"
    # Connections per process. Replicas x processes x (size + overflow) must stay below Postgres' max_connections,
    # or put PgBouncer in between (then DB_PREPARED_STATEMENTS=false and DB_STATEMENT_TIMEOUT_MS=0; set it on the role).
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT_SECONDS: float = 10.0
    DB_POOL_RECYCLE_SECONDS: int = 1800  # shorter than the idle timeout of cloud load balancers
    DB_STATEMENT_TIMEOUT_MS: int = 0  # 0 = none. The API sets one; the engine's set-based steps may run long
    DB_PREPARED_STATEMENTS: bool = True
    # Database roles the schema step creates (see security.py). Public requests run as the first, which row-level
    # security limits to what is published. The second is for services that connect without owning the tables.
    DB_PUBLIC_ROLE: str = "propdocs_public"
    DB_APP_ROLE: str = "propdocs_app"
    MANAGE_SCHEMA: bool = True  # false: a deploy job upgrades the schema and services only wait for it
    SHARED_DRIVES_ROOT: Path = VAR_DIR / "shared_drives"
    GROUND_TRUTH_PATH: Path = VAR_DIR / "hidden" / "ground_truth.csv"
    DEMO_STATE_PATH: Path = VAR_DIR / "demo_state.json"

    # Demo corpus. None means the 200-row CC0 sample bundled with the engine.
    KC_DATA_PATH: Path | None = None
    SEED: int = 42
    # Your own data instead of the demo: set DEMO_DATA=false and point MASTER_LIST_PATH at a CSV of properties.
    DEMO_DATA: bool = True
    MASTER_LIST_PATH: Path | None = None
    PROPERTY_COUNT: int = 200

    # Matching and routing policy
    AUTO_ACCEPT_THRESHOLD: float = 0.85
    REVIEW_THRESHOLD: float = 0.50
    AMBIGUITY_MARGIN: float = 0.05
    TOP_K_CANDIDATES: int = 3
    SPOT_CHECK_RATE: float = 0.05  # share of automatically filed documents a person confirms, picked at random
    MAX_PDF_PAGES: int = 20
    TEXT_EXCERPT_CHARS: int = 60_000  # matching reads all of it; a lease can name its premises pages in

    # Reading scans (Tesseract). Languages are Tesseract codes joined by "+", for example eng+hin+mar.
    OCR_ENABLED: bool = True
    OCR_LANGUAGES: str = "eng"
    OCR_DPI: int = 300
    OCR_MAX_PAGES: int = 10
    OCR_MIN_CONFIDENCE: float = 80.0  # a scan read with less certainty than this always goes to a person

    # API
    DEFAULT_PAGE_SIZE: int = 50
    MAX_PAGE_SIZE: int = 200
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5174", "http://127.0.0.1:5174",
    ]

    # Engine worker
    ENGINE_POLL_SECONDS: float = 2.0
    ENGINE_HEARTBEAT_STALE_SECONDS: int = 30
    JOB_LEASE_SECONDS: int = 90  # a worker silent for this long is presumed dead and its work handed over
    JOB_PART_SIZE: int = 250  # documents per part: large enough to be cheap to claim, small enough to share
    SYNC_INTERVAL_SECONDS: int = 0  # 0 = no scheduled sync

    # Connectors MCP server. Empty URL = the engine reads mounted folders directly.
    CONNECTORS_MCP_URL: str = ""
    CONNECTOR_CACHE_DIR: Path = VAR_DIR / "connector_cache"
    CONNECTOR_TIMEOUT_SECONDS: float = 60.0

    # "demo" or "production". Production refuses to start with demo passwords and always requires sign-in.
    ENVIRONMENT: str = "demo"

    # Platform security. SECRET_KEY encrypts stored credentials (SSO, connectors) and signs sessions:
    # set a long random value in every real deployment (python -c "import secrets;print(secrets.token_urlsafe(48))").
    SECRET_KEY: str = "dev-only-change-me-dev-only-change-me-dev-only"
    SECRET_KEY_PREVIOUS: str = ""  # while changing SECRET_KEY: the old one, until cli.rotate_secrets has run
    ADMIN_PUBLIC_URL: str = "http://localhost:8081"  # SSO redirect URIs are built from this
    WEBSITE_PUBLIC_URL: str = "http://localhost:8080"
    API_PUBLIC_URL: str = "http://localhost:8000"
    SESSION_HOURS: int = 10
    SESSION_IDLE_MINUTES: int = 120
    SECOND_FACTOR: str = "OFF"  # OFF | ADMINS | EVERYONE (constants.SecondFactorPolicy); new installations: ADMINS
    TRUSTED_PROXY_HOPS: int = 1  # proxies in front of the backend that append to X-Forwarded-For (our nginx is one)
    MCP_ALLOWED_HOSTS: list[str] = []  # extra Host values for the platform MCP; API_PUBLIC_URL is always allowed
    SESSION_COOKIE_SECURE: bool = False  # True behind HTTPS
    # One-click sign-in as a demo user of each role, for local demos only. Anyone who can reach the console gets
    # in, so it must stay off wherever real data or a public network is involved.
    DEMO_LOGIN: bool = False

    # Whose console this is: shown beside the PropDocs logo and on the sign-in page.
    ORGANISATION: str = "Northgate Industrial"

    # Object storage for document bytes (see propdocs_core.storage): none | local | s3.
    OBJECT_STORE: str = "none"
    OBJECT_STORE_DIR: Path = VAR_DIR / "objects"
    S3_ENDPOINT: str = "localhost:9000"  # host:port, no scheme
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = ""
    S3_BUCKET: str = "propdocs-documents"
    S3_SECURE: bool = False  # True for TLS endpoints such as AWS S3
    S3_REGION: str = ""
    STORAGE_CONSOLE_URL: str = "http://localhost:9001"

    # Orchestration. SCHEDULER=airflow hands the schedule to Airflow (the engine stops self-scheduling);
    # SERVICE_TOKEN authenticates Airflow on the internal API (empty = internal API off).
    SCHEDULER: str = "engine"
    LEARNING_SCHEDULE: str = "weekly"  # daily | weekly | monthly | off
    SERVICE_TOKEN: str = ""
    AIRFLOW_URL: str = ""  # where the backend reaches Airflow, e.g. http://airflow:8080
    AIRFLOW_PUBLIC_URL: str = "http://localhost:8090"  # where a browser does, for the "Open Airflow" links
    AIRFLOW_USER: str = "admin"
    AIRFLOW_PASSWORD: str = ""  # empty = Airflow is open (the local demo)

    # Data catalogue (DataHub). Either or both: the metadata service URL, and/or a JSON file of proposals.
    DATAHUB_GMS_URL: str = ""
    DATAHUB_TOKEN: str = ""
    CATALOG_FILE: str = ""

    # Shared cache and rate limits (Valkey or Redis). Empty = none: every read goes to the database and rate limits
    # count per process. Losing it costs speed, never correctness.
    CACHE_URL: str = ""
    CACHE_TTL_SECONDS: int = 60
    PUBLIC_REQUESTS_PER_MINUTE: int = 600  # per visitor address on the public API; 0 = no limit

    # Housekeeping: how long operational records are kept. 0 = for ever. The audit log is never touched.
    KEEP_CONNECTOR_CALLS_DAYS: int = 90
    KEEP_RUNS_DAYS: int = 365
    KEEP_CLOSED_ENQUIRIES_DAYS: int = 0  # personal data: set it to what your privacy notice promises

    METRICS_PORT: int = 0  # the engine's own /metrics and health port; 0 = off

    # Search service. Empty URL = no search service; the API answers listing searches from SQL.
    SEARCH_SERVICE_URL: str = ""
    SEARCH_TIMEOUT_SECONDS: float = 3.0


SETTINGS = Settings()
