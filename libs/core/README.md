# propdocs-core

The shared library of the PropDocs Python services. It holds what more than one service must agree on, and nothing
service-specific.

| Module | Contents |
|---|---|
| `config` | `SETTINGS`: every value, from `PDR_*` environment variables until it is changed in the console |
| `environment` | What an administrator sets under Settings → Configuration: the fields, their checks, encrypted storage |
| `runtime` | Applies what was changed in the console to `SETTINGS`, in every service, within seconds; the matching `TUNABLES` |
| `crypto` | Fernet encryption of stored secrets (SSO client secrets, connector credentials), keyed by `PDR_SECRET_KEY`; reads the previous key too while it is being changed |
| `security` | What Postgres itself refuses: row-level security for the website, append-only history, the roles |
| `service_auth`, `mcp_link` | The token between services, and calling the connectors with it |
| `cache` | The shared cache (Valkey or Redis), optional; each server remembers for itself without it |
| `idempotency` | The `Idempotency-Key` header: do it once, however often it is asked |
| `observability` | Prometheus metrics, and the id that follows a request through every service |
| `preflight` | Refuses to start in production with demo settings |
| `migrations` | Ordered schema upgrades |
| `storage` | The content-addressed store for original files |
| `spot_checks`, `evaluation` | Measuring automatic filing, on your documents and on held-out ones |
| `logs` | Logging setup shared by every service: JSON lines or plain text (`PDR_LOG_FORMAT`), level `PDR_LOG_LEVEL` |
| `constants` | Vocabularies (`DocStatus`, `DocType`, `JobKind`, `CodeHitKind`, ...) and policy sets |
| `db` | SQLAlchemy engine, `session_scope`, `get_session`, `init_db` |
| `models` | ORM tables. Pipeline: `PROPERTIES`, `SOURCES`, `DOCUMENTS`, `MATCH_CANDIDATES`, `ASSIGNMENTS`, `AUDIT_LOG`, `ALIASES`, `RUNS`, `JOBS`, `JOB_PARTS`, `MATCH_MODELS`, `SPOT_CHECKS`, `ENGINE_HEARTBEATS`. Platform: `USERS`, `SESSIONS`, `IDENTITY_PROVIDERS`, `APP_SETTINGS`, `CONNECTIONS`, `CONNECTOR_CALLS`, `API_TOKENS`, `PLATFORM_EVENTS`, `SITE_CONTENT`, `SITE_REVISIONS`, `ENQUIRIES`, `IDEMPOTENCY_KEYS`, `SCHEMA_MIGRATIONS` |
| `connectors` | The `SourceConnector` contract, the local-folder connector, the registry, and `catalog`: the console form for every connector kind |
| `text` | Address and filename normalisation |
| `publish` | The publication policy (accepted + public doc type) and `published_counts` |
| `jobs` | `enqueue_job`: the producer side of the job queue |
| `search` | `ListingQuery` contract and the HTTP client for the search service |

Install: `pip install -e libs/core`.
