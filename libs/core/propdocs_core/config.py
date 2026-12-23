"""Runtime settings shared by every Python service.

Every tunable is a SCREAMING_SNAKE field, overridable with a ``PDR_``-prefixed environment variable
(for example ``PDR_DATABASE_URL``). Many can also be changed in the console, which wins (``environment`` and
``runtime``). Defaults suit local development run from the repository root:
SQLite and generated data under ``./var``. The Docker stack overrides them per service.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

VAR_DIR = Path.cwd() / "var"


class Settings(BaseSettings):
    """Configuration for the API, the engine and the search service."""

    model_config = SettingsConfigDict(env_prefix="PDR_", env_file=".env", extra="ignore")

    # Storage
    DATABASE_URL: str = f"sqlite:///{(VAR_DIR / 'propdocs.db').as_posix()}"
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
    ADMIN_PUBLIC_URL: str = "http://localhost:8081"  # SSO redirect URIs are built from this
    WEBSITE_PUBLIC_URL: str = "http://localhost:8080"
    API_PUBLIC_URL: str = "http://localhost:8000"
    SESSION_HOURS: int = 10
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

    # Search service. Empty URL = no search service; the API answers listing searches from SQL.
    SEARCH_SERVICE_URL: str = ""
    SEARCH_TIMEOUT_SECONDS: float = 3.0


SETTINGS = Settings()
