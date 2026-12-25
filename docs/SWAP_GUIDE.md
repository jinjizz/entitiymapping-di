# Swap guide: each piece, and what you would replace it with

Five pieces do the work: **source, matcher, review, publish, auth**. Each sits behind a small interface, so your
team can replace any one of them with something you already run, without touching the others. Everything is open
source and runs on your own infrastructure.

## The five pieces

| Piece | What it does | Today | Your equivalent (swap in) | Interface | Effort |
|---|---|---|---|---|---|
| **Source** | Lists and fetches documents | Mounted folder exports in the demo; SharePoint (Graph, app-only) and Google Drive (service account) providers built and tested against recorded API responses; any MCP server via Discover + tool mapping | Graph delta tokens, Drive `changes.list`, Box, S3 | `probe` / `list_files` / `read_bytes` per provider folder (`services/connectors/propdocs_connectors/providers/`, contract in `providers/base.py`) | A live tenant: app registration, admin consent and a sandbox site (about a day once access exists) |
| **Matcher** | Decides which property a document belongs to | Text extraction with OCR for scans, whose-address reading, indexed blocking, then the rule scorer or a trained model (one live, promoted by champion/challenger on held-out documents), then routing rules no score can override | Your property master as a CSV ([YOUR_DATA.md](YOUR_DATA.md)) or straight from Yardi/MRI; another OCR reader (PaddleOCR, Docling, Textract, Azure DI) as one class in `pdf/ocr.py`; Splink or another model behind the same `score(doc, top_k)` | `PROPERTIES` table, `extract_pdf()`, `Scorer` / `ProbabilisticScorer` + `route()` (`propdocs_engine/matching`); `MATCH_MODELS` registry; thresholds in the console | Days; thresholds are a console change |
| **Review** | A person confirms or corrects anything not certain | Admin console queue, every decision in the audit log | Your team's existing approval step, or keep the console | `POST /api/admin/documents/{id}/assign` and `/discard`; `AUDIT_LOG` table | Hours to keep, days to embed elsewhere |
| **Publish** | Puts approved public documents on the listing | Accepted + public doc type only; listings site reads a read-only API | Your existing website calls the same API or reads the `ASSIGNMENTS` table; your own policy (e.g. four-eyes for leases) | `PUBLIC_DOC_TYPES`, `refresh_publication` (`libs/core/propdocs_core/publish.py`); `GET /api/listings/*` | Hours |
| **Auth** | Who may review, and who did what | Built-in sign-in with Entra ID, Google Workspace, any OpenID Connect directory or SAML, a second factor, and SCIM to remove people; every decision records the signed-in person. Local demo sign-in offers one account per role instead | Okta, Auth0, Keycloak, Ping: fill in *Settings → Sign-in*, no code | `identity/` in the backend (`oidc.py`, `saml.py`, `second_factor.py`, `session.py`); `USERS` table | An hour |

## Plumbing underneath (standard parts, replace freely)

| Part | Today | Swap in |
|---|---|---|
| Database + job queue | Postgres 16 (`SKIP LOCKED` queue with leases; runs split into parts) | Managed Postgres (RDS, Cloud SQL, Azure); SQS/Celery only if volume demands it |
| Search | OpenSearch behind its own service; SQL fallback | Elasticsearch, Postgres full-text, Algolia |
| File storage | MinIO, content-addressed by sha256 (`propdocs_core/storage.py`; `PDR_OBJECT_STORE=s3`) | AWS S3, Cloudflare R2, Ceph: fill in *Settings → Configuration → Document storage*; the files are copied on the next run. Azure Blob: one more class behind `ObjectStore` |
| Orchestration | Airflow 3: pipeline DAG every 15 min, learning DAG weekly; tasks queue engine jobs on `/internal/jobs/{kind}` | Dagster, Prefect, Argo or cron calling the same endpoint; managed Airflow (MWAA, Cloud Composer, Astronomer) with the same DAGs |
| Cache | Valkey, optional | Redis, or a managed one: `PDR_CACHE_URL`. Without any, each backend remembers for itself |
| HTTPS edge | Caddy (`docker-compose.tls.yml`) | nginx, Traefik, a cloud load balancer: set `PDR_TRUSTED_PROXY_HOPS` |
| Hosting | Docker Compose, or [Kubernetes](KUBERNETES.md) with the Helm chart; one image per service | ECS, Azure Container Apps |

**Already pluggable from the console:** Airflow, storage, search and DataHub (Settings → Configuration), sign-in (Entra ID, Google Workspace, any OpenID Connect or SAML directory, Settings → Sign-in), document
sources (SharePoint, Drive, any MCP server, a network share: Sources), and machine access for your own agents
(Settings → AI tools, read-only). None of these needs a code change or a redeploy.

**What stays yours regardless:** the audit log (who approved what, when, and why), the ground truth built by
reviewers, and the rule that nothing reaches the public site without a calibrated match or a human approval.

**Monitoring, if asked:** alert on four numbers: published documents not accepted (must be zero), measured accuracy from
the spot checks, age of the oldest item in review, and auto-match rate against its baseline. The console shows all four; Prometheus reads them from
`/metrics`, and the alerts are written: [OPERATIONS.md](OPERATIONS.md#alerts).
