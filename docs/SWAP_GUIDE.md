# Swap guide: each piece, and what you would replace it with

Five pieces do the work: **source, matcher, review, publish, auth**. Each sits behind a small interface, so your
team can replace any one of them with something you already run, without touching the others. Everything is open
source and runs on your own infrastructure.

## The five pieces

| Piece | What it does | Today | Your equivalent (swap in) | Interface | Effort |
|---|---|---|---|---|---|
| **Source** | Lists and fetches documents | Mounted folder exports in the demo; SharePoint (Graph, app-only) and Google Drive (service account) providers built and tested against recorded API responses; any MCP server via Discover + tool mapping | Graph delta tokens, Drive `changes.list`, Box, S3 | `probe` / `list_files` / `read_bytes` per provider folder (`services/connectors/propdocs_connectors/providers/`, contract in `providers/base.py`) | A live tenant: app registration, admin consent and a sandbox site (about a day once access exists) |
| **Matcher** | Decides which property a document belongs to | Text extraction + blocking + fuzzy scoring, thresholds 0.85 / 0.50 | Your property master (Yardi/MRI/listings DB) as the target list; OCR (ocrmypdf, Textract, Azure DI) for scans; a learned model in place of `Scorer` | `PROPERTIES` table, `extract_pdf()`, `Scorer` + `route()` (`propdocs_engine/matching`); thresholds in env | Days; thresholds are a config change |
| **Review** | A person confirms or corrects anything not certain | Admin console queue, every decision in the audit log | Your team's existing approval step, or keep the console | `POST /api/admin/documents/{id}/assign` and `/discard`; `AUDIT_LOG` table | Hours to keep, days to embed elsewhere |
| **Publish** | Puts approved public documents on the listing | Accepted + public doc type only; listings site reads a read-only API | Your existing website calls the same API or reads the `ASSIGNMENTS` table; your own policy (e.g. four-eyes for leases) | `PUBLIC_DOC_TYPES`, `refresh_publication` (`libs/core/propdocs_core/publish.py`); `GET /api/listings/*` | Hours |
| **Auth** | Who may review, and who did what | Built-in OIDC sign-in with Entra ID or Google Workspace (PKCE, JWKS-verified id_token, tenant check); every decision records the signed-in person. An open demo mode uses a reviewer name instead | Okta, Auth0 or any OIDC directory: add a provider beside `identity/providers.py`; or an SSO proxy in front | `identity/` in the backend (`oidc.py`, `providers.py`, `session.py`); `USERS` table | Hours for another OIDC directory |

## Plumbing underneath (standard parts, replace freely)

| Part | Today | Swap in |
|---|---|---|
| Database + job queue | Postgres 16 (`SKIP LOCKED` queue) | Managed Postgres (RDS, Cloud SQL, Azure); SQS/Celery only if volume demands it |
| Search | OpenSearch behind its own service; SQL fallback | Elasticsearch, Postgres full-text, Algolia |
| File storage | Shared volume, content-addressed by sha256 | S3 / Azure Blob |
| Scheduling | Engine syncs every 5 min, plus on-demand jobs via `POST /api/admin/jobs/{kind}` | Airflow, Dagster or cron calling the same endpoint |
| Hosting | Docker Compose, one image per service | Kubernetes / ECS / Azure Container Apps |

**Already pluggable from the console:** sign-in (Entra ID or Google Workspace, Settings → Single sign-on), document
sources (SharePoint, Drive, any MCP server, a network share: Connectors), and machine access for your own agents
(Settings → MCP access, read-only tokens). None of these needs a code change or a redeploy.

**What stays yours regardless:** the audit log (who approved what, when, and why), the ground truth built by
reviewers, and the rule that nothing reaches the public site without a calibrated match or a human approval.

**Monitoring, if asked:** alert on three numbers: published documents not accepted (must be zero), age of the oldest
item in review, and auto-match rate against its baseline. The console shows all three; any metrics stack can
scrape them from `/api/admin/metrics`.
