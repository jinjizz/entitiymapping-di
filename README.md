# PropDocs Resolver

**Entity resolution for documents.** PropDocs maps every file in an organisation's document repositories to the
real-world entity it belongs to (here, a building in the property master list), with a calibrated confidence, a
person in the loop for anything uncertain, and a full audit trail. Then it publishes only what is safe to publish.

[Project page](https://jinjizz.github.io/entitiymapping-di/) ·
[Test it end to end](docs/USER_JOURNEY.md) ·
[Architecture](docs/ARCHITECTURE.md) ·
[MCP guide](docs/MCP_GUIDE.md) ·
[Swap guide](docs/SWAP_GUIDE.md)

> Demonstration build for a fictional company, Northgate Industrial. Properties are sampled from a public dataset;
> addresses, codes and the whole document corpus are synthetic and built to break the matcher.

## Contents

- [The problem](#the-problem)
- [Quick start](#quick-start)
- [Demo accounts and local credentials](#demo-accounts-and-local-credentials)
- [Who uses it](#who-uses-it)
- [User journey](#user-journey)
- [How it works](#how-it-works)
- [Architecture](#architecture)
- [The console](#the-console)
- [Platform features](#platform-features)
- [Security](#security)
- [Matching](#matching)
- [Data](#data)
- [Configuration](#configuration)
- [Development and tests](#development-and-tests)
- [Repository layout](#repository-layout)
- [Honest limits](#honest-limits)
- [Path to production](#path-to-production)
- [License](#license)

## The problem

Documents live scattered across SharePoint, Google Drive and shared folders under inconsistent names: typo'd
addresses, corrupted codes, misfiled scans, duplicates across sources. Someone has to decide which building each
one belongs to before a brochure can go on a listing, and a wrong guess publishes the wrong file.

PropDocs connects those sources, reads every PDF, scores it against the master list, files the confident matches,
routes the uncertain ones to a person, and learns from every decision.

**Connect → Resolve → Review → Publish.** Nothing reaches the public site without either a match above a calibrated
threshold or a person's approval. The rule is enforced server-side and monitored as a hard-zero invariant.

## Quick start

Requires Docker Desktop.

```powershell
docker compose up -d --build                              # about 3 minutes the first time
docker compose run --rm -e PDR_FORCE_RESEED=1 bootstrap    # reset the demo data at any time (about 6 seconds)
```

| URL | What |
|---|---|
| http://localhost:8080 | Public website: search, markets, building pages with verified documents, contact |
| http://localhost:8081 | Staff console: one-click demo sign-in, no passwords |
| http://localhost:8090 | Airflow: the pipeline and weekly retraining schedules |
| http://localhost:8000/docs | API reference (OpenAPI) |
| http://localhost:9001 | MinIO console (credentials below) |

Stop with `docker compose down` (keeps data); add `-v` to delete the volumes too.

## Demo accounts and local credentials

Everything here is a throwaway default for the local demo, already visible in `docker-compose.yml`. Override every
value (environment variables or a `.env` file) before running anywhere shared.

**Console, http://localhost:8081:** no passwords. The sign-in page lists one demo account per role; click
**Sign in** next to it.

| Role | Demo account |
|---|---|
| Administrator | Alex Admin |
| Documents team | Dana Documents |
| Website team | Wren Website |

**Supporting services**

| Service | Where | User | Password / key |
|---|---|---|---|
| MinIO console | http://localhost:9001 | `propdocs` | `dev-only-minio-secret-change-me` (`PDR_S3_SECRET_KEY`) |
| Airflow | http://localhost:8090 | none | Demo mode: every visitor is an administrator |
| PostgreSQL | inside Docker only: `docker compose exec postgres psql -U propdocs propdocs` | `propdocs` | `propdocs` |
| Airflow → backend | internal service token | | `dev-only-orchestrator-token-change-me` (`PDR_SERVICE_TOKEN`) |
| Secret encryption | | | `dev-only-propdocs-demo-secret-change-me` (`PDR_SECRET_KEY`) |

Microsoft and Google sign-in start switched off; an administrator sets them up in **Settings → Company sign-in**.
Access keys for AI tools are created in **Settings → Access keys for AI tools** and shown once.

> In any shared deployment: set random `PDR_SECRET_KEY`, `PDR_S3_SECRET_KEY` and `PDR_SERVICE_TOKEN`, change the
> Postgres password, leave `PDR_DEMO_LOGIN` off, and put Airflow behind real authentication.

## Who uses it

| Who | Where | What they do |
|---|---|---|
| Visitors (tenants, brokers) | Website, :8080 | Search buildings, open verified documents, send an enquiry or book a tour |
| Administrator | Console, :8081 | Everything, plus the activity log, the Platform page (every service, its logo and health), company sign-in, people and access keys |
| Documents team | Console, :8081 | Review queue, documents, properties, connections, runs and matching |
| Website team | Console, :8081 | Properties (add, edit, hide, attach documents), the website editor and enquiries |
| AI assistants | Platform MCP, :8000/platform/mcp | Look up buildings, documents and the review queue, read-only, with an access key |

The demo sign-in offers one account per role (Alex Admin, Dana Documents, Wren Website). Each role is enforced by the
backend, not just hidden in the menu: the website team calling a matching route, or either team calling the activity
log, gets `403`. Microsoft and Google sign-in are always offered; until an administrator sets one up, its button
explains who can turn it on.

> Demo sign-in (`PDR_DEMO_LOGIN`) is for local use only. Leave it unset anywhere shared; people then sign in with
> Microsoft Entra ID or Google Workspace and an administrator gives them a role.

## User journey

The full guide, with what to expect at every step, is **[docs/USER_JOURNEY.md](docs/USER_JOURNEY.md)** (about 20
minutes, from a fresh reset). In short:

1. **Visitor:** the website page for *19726 10th St SE* has no documents yet.
2. **Documents team:** the Overview shows 124 documents waiting. In the review queue, that building's brochure
   scored 0.80 (it sat in an old marketing folder with no code). Approve it; the website shows it at once.
3. **Properties:** the building now lists the brochure, readable in a small viewer. Other buildings suggest waiting
   documents to attach with one click; leases attach but stay internal.
4. **Connections and Runs:** test a source, read every call it made, start a run, pause the Airflow schedule.
5. **Website team:** edit the home page by clicking it, review before and after, publish, restore a version, then
   answer an enquiry sent from the website.
6. **Administrator:** see the approval in the activity log, open Platform (Postgres, MinIO, OpenSearch, Airflow, sources and sign-in at a glance), set up company sign-in, and
   retrain the matcher: the queue drops to about 35 while nothing unapproved goes public.

## How it works

```
 1 Collect   connectors read SharePoint, Google Drive, shared folders or any MCP server (read-only, every call logged)
 2 Read      the engine stores each file once by content hash and pulls out its text, codes and addresses
 3 Match     each document is scored against the buildings that share a code, parcel, alias or ZIP
 4 Decide    a confident match is filed automatically; anything less waits in the review queue for a person
 5 Publish   the website shows only documents that passed step 4, and every decision is in the activity log
 6 Learn     reviewer decisions become aliases and training labels; a better matcher goes live only if it wins
```

**Built to scale**

- **Blocking, not brute force:** each document is scored only against candidates sharing a code, parcel, alias or
  ZIP, so cost grows with documents, not documents × entities.
- **Incremental by content hash:** unchanged files are never re-read; byte-identical copies inherit a verified match.
- **Horizontal workers:** the engine claims jobs with `FOR UPDATE SKIP LOCKED`, so `--scale engine=N` just works.
- **Learns from people:** every correction becomes a scoped alias and a training label. A Fellegi-Sunter matcher
  learns how much each clue is worth and goes live only if it beats the current matcher on documents it has never
  seen (95% vs 40% automated at 100% precision on the synthetic held-out set).
- **Orchestrated, not cron'd:** Airflow schedules the pipeline and weekly retraining, retries failures and fails the
  run when a data-quality invariant breaks; engine workers do the work.
- **Content-addressed storage:** every file is stored once in MinIO (any S3 API) under its sha256.
- **Catalogued:** every run publishes datasets, schemas, owners, a glossary and lineage in DataHub's format.
- **Replaceable matcher:** the master list, scorer and thresholds are interfaces, so the same pipeline maps
  documents to tenants, assets, contracts or any other entity list.

## Architecture

The full design, with diagrams, the matching maths and the trade-offs, is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

Ten long-running containers, seven of them our own services, plus one-shot `bootstrap` and `airflow-db` steps. Two
optional MCP servers (SharePoint, Google Drive) start with `--profile cloud`. Each service is its own folder under
`services/` with its own Dockerfile, package and README. The Python services share one library, `libs/core`, which holds the domain model
and the contracts between them. Airflow (not drawn) queues stages through the backend; the engine stores document
bytes in MinIO, from which the backend streams PDFs.

```
  public :8080 ──► website ──(/api/listings/* only)──┐        ┌── admin ◄── staff :8081
                   nginx+SPA                         ▼        ▼   nginx+SPA
                                               ┌──────────────────┐
                                               │     backend      │ FastAPI :8000
                                               │ reads, decisions │
                                               └──┬─────────┬─────┘
                                  enqueue job     │         │  search / refresh (HTTP, SQL fallback)
                                                  ▼         ▼
  connectors ──► ┌──────────────┐  JOBS queue ┌──────────┐ ┌──────────────┐    ┌────────────┐
  (MCP: sources) │    engine    │◄────────────│ postgres │ │    search    │───►│ opensearch │
                 │ sync,extract,│────────────►│  system  │◄│  :8100 owns  │    │  fuzzy idx │
                 │ match, route │  results    │of record │ │  the index   │    └────────────┘
                 └──────┬───────┘             └──────────┘ └──────▲───────┘
                        └──────────── rebuild index after each job ┘
```

| Service | Folder | Role |
|---|---|---|
| `website` | `services/website` | Public site: property search, markets, building pages with verified documents, About and Contact with a working enquiry form. Its nginx forwards `/api/listings/*` only, so admin routes do not exist on the public origin. |
| `admin` | `services/admin` | Staff console, filtered by role: overview, review queue, documents, properties, connections, runs, matching, website editor, enquiries, activity log, platform, settings and a help centre. Ctrl/⌘ K jumps anywhere. |
| `backend` | `services/backend` | FastAPI. Read models, review decisions, job enqueueing. Never runs pipeline code. Stateless, 2 workers. |
| `engine` | `services/engine` | Entity-resolution worker: sync, archive, extract, match, route, train, quality checks. Claims jobs (`FOR UPDATE SKIP LOCKED`, so `--scale engine=N` works) and heartbeats. Also runs the one-shot `bootstrap`. |
| `connectors` | `services/connectors` | MCP server over the document repositories (`list_sources`, `list_files`, `fetch_file`, `test_source`, `discover_server`). The only service with source access; one JSON log line per call. The engine reads sources through it. |
| `search` | `services/search` | Owns the OpenSearch index: listing search, full rebuild, per-property refresh. If it or OpenSearch is down, the backend answers from SQL. |
| `orchestrator` | `services/orchestrator` | Apache Airflow 3 with two DAGs: the pipeline every 15 minutes (sync and read, match, quality gate) and weekly retraining. Each task queues an engine job on the backend's internal API and waits for it. |
| `postgres` | `postgres:16-alpine` | System of record and the job queue (Airflow keeps its metadata in a separate database on the same server). |
| `minio` | MinIO (S3 API) | Original document bytes, stored once per sha256. The API streams PDFs from it. |
| `opensearch` | `opensearchproject/opensearch:2.19.1` | Typo-tolerant listing index (a rebuildable projection of Postgres). |

## The console

| Page | Who | What it does |
|---|---|---|
| Overview | everyone | Four KPIs (listings with documents, share filed without a person, waiting for a person, enquiries), the publish invariant, and tabs for the five-step process with a 14-day decision trend, breakdowns and activity |
| Review queue | admin, documents team | Uncertain matches with the PDF, candidate buildings (photo and hover card) and the evidence in sentences |
| Documents | admin, documents team | Every file with its status, journey and the buildings it may belong to |
| Properties | everyone | Every building, filtered by state (no public documents, documents waiting, hidden), city, or a document type it has or is missing, and sorted by what needs attention; add, edit or hide; read documents in a small viewer; attach suggested ones |
| Connections | admin, documents team | Sources with their status and test; *Read log* of every read |
| Runs | admin, documents team | Engine jobs with live progress; the Airflow schedule page by page, run now, pause |
| Matching | admin, documents team | *How it works* (the decision drawn out), the live matcher and retraining, settings, calibration |
| Website editor, Enquiries | admin, website team | Edit and publish the public site; answer enquiries |
| Activity log, Platform, Settings | admin | Every decision; every service with its logo, purpose and health; sign-in, people and access keys |

Every page has **About this page** (what it is for, what you can do, its tabs, who uses it). The **Help centre** has two
tabs: *Pages*, a searchable guide to every page shown beside the menu's list, and *Roles*, what each role can and
cannot do. Lists are paged with the controls above them, multi-view pages use tabs kept in the
address, the sidebar folds to icons (Ctrl+B), and Ctrl/⌘ K jumps anywhere.

## Platform features

- **Single sign-on, no broker:** Microsoft Entra ID and Google Workspace over OpenID Connect (authorization code +
  PKCE, nonce, id_token verified against the directory's JWKS, tenant / hosted-domain check). Paste the app
  registration, press *Test connection* (proves the client ID and secret without signing anyone in), then turn it on.
  *Access & people* switches the console to "sign-in required"; the first person to sign in becomes admin.
  Secrets are Fernet-encrypted with `PDR_SECRET_KEY` and never returned to the browser.
- **Plug-and-play connectors:** SharePoint (Graph, app-only), Google Drive (service account), a mounted network
  share, or **any MCP server**: *Discover tools* lists what it offers and, when it does not speak
  `list_files` / `fetch_file`, pre-fills an editable tool mapping. Server URLs pass an outbound guard (no cloud
  metadata, private hosts only by name). A connector can only be switched on after a test
  passes. Every read goes through the connectors MCP service and is logged (*Connections → Read log*).
- **SharePoint and Google Drive MCP servers:** each provider also runs as its own MCP server
  (`docker compose --profile cloud up sharepoint-mcp gdrive-mcp`, ports 8301 / 8302), so a client can keep
  repository credentials inside their own network and connect PropDocs to it as "Any MCP server".
- **Platform MCP server:** `http://localhost:8000/platform/mcp` (streamable HTTP, Bearer key from Settings → Access
  keys for AI tools). Read-only tools: `platform_health`, `search_properties`, `property_documents`, `review_queue`,
  `explain_document`. Point Claude or any MCP client at it; it can look and explain, never approve or publish.
  How to add a tool, a repository or your own MCP server: [`docs/MCP_GUIDE.md`](docs/MCP_GUIDE.md), with
  copy-ready templates in [`templates/mcp/`](templates/mcp/).
- **Roles:** administrator, documents team and website team. The backend checks the role on every console route,
  by area (documents, properties, matching, runs, connections, website, enquiries, platform) and by read or change.
- **Website editor:** every page of the public site (home, about, contact, building pages, contact details,
  footer and an optional announcement bar). The live page sits on the left like a document: point at a part to see
  its name, click it to edit only that part on the right, or type straight over a heading. Plain text, rich text,
  photos from an approved library, and lists you can add to, remove from and reorder; computer, tablet and phone
  previews; `{buildings}`, `{markets}`, `{documents}`, `{phone}` and `{email}` fill in live figures. Drafts, a
  before-and-after review, publish, and restore any earlier version. Layout and brand stay fixed by design.
- **Enquiries:** the website's contact form posts to `/api/listings/enquiries` (validated, rate-limited per
  visitor, with a hidden field that drops bot submissions). Staff work them as New → Contacted → Closed.
- **Lists page, never scroll forever:** documents, review queue, buildings, runs, Airflow runs, activity, enquiries,
  settings history and source reads are served a page at a time with a total; the page controls sit above each list.
- **Settings without a deploy:** thresholds, timings and session length are editable in *Matching → Settings*, range
  checked and recorded; infrastructure values are shown read-only.

## Security

- **Publishing is a hard rule.** Only a calibrated match or a person's approval publishes, and only public document
  types (brochures, flyers, plans, photos). Monitored as a hard zero on the Overview and in the quality gate.
- **Roles on the server.** Every console router has an area guard; hiding a page is a convenience, not the control.
- **Sources are read-only and isolated.** Only `connectors` holds repository credentials; both MCP servers expose
  read-only tools only, enforced by contract tests. Remote MCP URLs pass an egress guard.
- **Secrets** are encrypted at rest (`propdocs_core.crypto`) and never returned to the browser.
- **The public origin cannot reach admin routes:** the website's nginx forwards `/api/listings/*` only. Enquiries
  are validated, rate-limited per visitor and screened with a honeypot field.
- **Audit:** every document decision in `AUDIT_LOG` (with matcher and policy versions), every configuration change
  in `PLATFORM_EVENTS`, every source read in `CONNECTOR_CALLS`.

## Matching

| Signal | Score |
|---|---|
| Alias (human-confirmed, scoped to doc type) | 0.95 |
| Copy of a human-verified file (same sha256) | 0.97 |
| Exact property code or exact parcel number | 0.75 + 0.25 × address similarity |
| Near-miss code (1 edit / transposition / look-alike) | 0.55 + 0.25 × address similarity |
| Address only | 0.80 × address similarity × ZIP factor |

That is the rule matcher (`rules-v1`). The learned matcher scores the same candidate pairs with Fellegi-Sunter
match weights (`log2(m/u)` per signal level, learned from reviewer decisions) and calibrates its own threshold;
it goes live only through a champion/challenger comparison on held-out documents. Every decision records the
matcher and policy version. Details: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md#entity-resolution).

Candidates are blocked by code, parcel, alias and ZIP, so a document is never scored against every property.
Scans with no text layer are capped at human review. The 0.85 auto-accept threshold is chosen on a calibration
split and checked on a 20% held-out split. On the synthetic set it reaches 100% held-out precision and automates
43% of matchable documents. In production, the same curve is recomputed from reviewer decisions.

## Data

- **Properties:** 200 parcels sampled (seed 42) from the King County house-sales dataset (Kaggle, CC0), bundled at
  `services/engine/propdocs_engine/seed/data/kc_house_sample.csv`, so no download is needed. Point `PDR_KC_DATA_PATH` at the full file to re-sample.
- **Synthetic, stated openly:** street addresses, property codes `zip-last6(PIN)`, and the whole document corpus.
- **Corpus:** 300 files in two sources, built to break the matcher:
  - clean codes
  - typo'd and abbreviated addresses
  - corrupted codes
  - misfiled documents
  - street-only references
  - lease succession and a true conflict
  - noise
  - image-only scans
  - truncated uploads
  - HTML saved as `.pdf`
  - extensionless PDFs
  - byte-identical duplicates across sources

  The hidden ground truth lets the engine be measured, not just demoed.

## Configuration

Infrastructure settings are environment variables named `PDR_<NAME>` (`libs/core/propdocs_core/config.py`). The
ones that matter most:

| Variable | Purpose |
|---|---|
| `PDR_DATABASE_URL` | Postgres in Docker; SQLite when unset for local development |
| `PDR_SECRET_KEY` | Encrypts stored secrets and signs sessions; **must** be a random value outside the demo |
| `PDR_DEMO_LOGIN` | One-click demo accounts; local only |
| `PDR_SESSION_COOKIE_SECURE` | `true` behind HTTPS |
| `PDR_SCHEDULER` | `airflow` or the engine's built-in timer |
| `PDR_OBJECT_STORE`, `PDR_S3_*` | `s3` (MinIO or any S3 API), `local` (a folder) or `none` |
| `PDR_FORCE_RESEED` | `1` rebuilds the demo data on the next `bootstrap` |

Behaviour people may change at run time (thresholds, timings, session length) lives in `TUNABLES`
(`libs/core/propdocs_core/runtime.py`) and is edited in *Matching → Settings*, range-checked and recorded.

## Development and tests

**Without Docker:** Python 3.11 and Node 22. Uses SQLite, SQL search and in-process jobs; same code, different settings.

```powershell
python -m pip install -r requirements-dev.txt   # every Python unit, editable
scripts\run_demo.ps1 -Local                     # website :5173, admin :5174, api :8000
```

**Checks** (all three must pass before a commit; see [AGENTS.md](AGENTS.md) for the working rules):

```powershell
python -m pytest -q        # every Python test, from the repository root
ruff check .               # lint
npm run typecheck          # both web apps and the shared UI kit
```

The test suite (100+ tests) seeds the synthetic corpus and drives the real API: the pipeline end to end, the
publish invariant, review and properties flows, roles and area guards, MCP read-only contracts, Airflow paging, the
Overview KPIs, sign-in and the website editor. For a manual pass, follow [docs/USER_JOURNEY.md](docs/USER_JOURNEY.md).

## Repository layout

```
libs/core/propdocs_core      shared library: settings, constants, db, ORM models, connectors, text normalisation,
                             publication policy, job-queue contract, search contract + HTTP client
services/backend             propdocs_api: routes, schemas, queries, review decisions, metrics, evaluation
services/engine              propdocs_engine: worker, pipeline (ingest, resolve, train, quality), pdf, matching
                             (rules, Fellegi-Sunter), seed, cli
services/orchestrator        Airflow image and DAGs (pipeline, learning); talks to the engine only through jobs
services/search              propdocs_search: FastAPI facade over the OpenSearch index
services/connectors          propdocs_connectors: MCP server exposing the document repositories
services/website             public listings (React 19, Vite, Tailwind v4, TanStack Query)
services/admin               staff console (same stack, plus a cmdk command palette, role-based navigation and a
                             help centre in src/help/knowledge.ts)
packages/shared              design tokens, UI primitives, API client and types for both frontends: a "lit surface"
                             language (depth from shadow stacks, not borders), Geist type, sonner toasts. The website
                             overrides the primary colour with the Northgate brand
templates/mcp                copy-ready starting points for a platform tool, a provider and a source server
tests/integration            cross-service tests (seed -> pipeline -> review -> publish through the API)
deploy/nginx                 shared nginx security headers
docs/USER_JOURNEY.md         a guided end-to-end test of the platform, with expected results
docs/ARCHITECTURE.md         how it all works: diagrams, matching maths, orchestration, scale, limits
docs/MCP_GUIDE.md            both MCP servers, how to add a tool or a repository, the security model
docs/SWAP_GUIDE.md           each piece, its interface, and what you would replace it with
site/                        the project page (static HTML, a question-and-answer guide, no tracking), deployed to GitHub Pages by .github/workflows/pages.yml
AGENTS.md                    working rules for anyone (person or agent) changing this repository
```

## Honest limits

- The document corpus and its labels are synthetic. Precision has to be measured on real reviewer decisions, which
  the system is built to collect; the numbers here are calibration, not a result.
- Scans without a text layer wait for a person until OCR is added.
- Airflow runs as one container in demo mode; its own UI does not ask for a password.
- Schema changes are additive-only; there is no migration history yet.

## Path to production

- **Identity:** SSO and roles are built in (above); set a random `PDR_SECRET_KEY`, `PDR_SESSION_COOKIE_SECURE=true`
  behind HTTPS, leave `PDR_DEMO_LOGIN` off, and turn on "sign-in required". Add four-eyes approval for sensitive
  document types.
- **Connectors:** the SharePoint and Drive providers do full listings today; switch them to Graph delta and Drive
  changes tokens for large libraries.
- **OCR:** add OCR for scans (ocrmypdf/Tesseract) at the existing `NO_TEXT_LAYER` plug point.
- **Semantic layer:** pgvector in the same Postgres for near-duplicate detection and retrieval, kept out of the
  match decision.
- **Catalogue:** the quality checks as DataHub assertions, and Airflow's DataHub plugin for task-level lineage.
- **Scale:** the engine is a horizontally scalable worker on a Postgres queue, ingest is batched and hash-incremental,
  and search is a projection that can be rebuilt at any time.

## License

Code and documentation are open source under the [Apache License 2.0](LICENSE). Bundled photographs, logos and the
sample dataset keep their own licences; see [NOTICE](NOTICE).
