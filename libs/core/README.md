# propdocs-core

The shared library of the PropDocs Python services. It holds what more than one service must agree on, and nothing
service-specific.

| Module | Contents |
|---|---|
| `config` | `SETTINGS`: every value, from `PDR_*` environment variables until it is changed in the console |
| `environment` | What an administrator sets under Settings → Configuration: the fields, their checks, encrypted storage |
| `runtime` | Applies what was changed in the console to `SETTINGS`, in every service, within seconds; the matching `TUNABLES` |
| `crypto` | Fernet encryption of stored secrets (SSO client secrets, connector credentials), keyed by `PDR_SECRET_KEY` |
| `logs` | Logging setup shared by every service: JSON lines or plain text (`PDR_LOG_FORMAT`), level `PDR_LOG_LEVEL` |
| `constants` | Vocabularies (`DocStatus`, `DocType`, `JobKind`, `CodeHitKind`, ...) and policy sets |
| `db` | SQLAlchemy engine, `session_scope`, `get_session`, `init_db` |
| `models` | ORM tables. Pipeline: `PROPERTIES`, `SOURCES`, `DOCUMENTS`, `MATCH_CANDIDATES`, `ASSIGNMENTS`, `AUDIT_LOG`, `ALIASES`, `JOBS`, `ENGINE_HEARTBEATS`. Platform: `USERS`, `IDENTITY_PROVIDERS`, `APP_SETTINGS`, `CONNECTIONS`, `CONNECTOR_CALLS`, `API_TOKENS`, `PLATFORM_EVENTS`, `SITE_CONTENT`, `SITE_REVISIONS` |
| `connectors` | The `SourceConnector` contract, the local-folder connector, the registry, and `catalog`: the console form for every connector kind |
| `text` | Address and filename normalisation |
| `publish` | The publication policy (accepted + public doc type) and `published_counts` |
| `jobs` | `enqueue_job`: the producer side of the job queue |
| `search` | `ListingQuery` contract and the HTTP client for the search service |

Install: `pip install -e libs/core`.
