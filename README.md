# PropDocs Resolver

**Entity resolution for documents, at scale.** PropDocs maps every file in an organisation's document
repositories to the real-world entity it belongs to (here, a property in the master list), with a calibrated
confidence, a human in the loop for anything uncertain, and a full audit trail. Then it publishes only what is
safe to publish.

Documents live scattered across SharePoint, Google Drive and shared folders, under inconsistent names: typo'd
addresses, corrupted codes, misfiled scans, duplicates across sources. PropDocs connects those sources, extracts
every PDF, scores each one against the master list, routes uncertain matches to reviewers, and learns from every
decision.

**Connect → Resolve → Review → Publish.** Nothing reaches the public site without either a match above a
calibrated threshold or a human approval. That rule is enforced server-side and monitored as a hard-zero invariant.

### Built to scale

- **Blocking, not brute force:** each document is scored only against candidates sharing a code, parcel, alias or
  ZIP, so cost grows with documents, not documents × entities.
- **Incremental by content hash:** unchanged files are never re-read; byte-identical copies inherit a verified match.
- **Horizontal workers:** the engine claims jobs with `FOR UPDATE SKIP LOCKED`, so `--scale engine=N` just works.
- **Learns from reviewers:** every correction becomes a scoped alias and a training label. A Fellegi-Sunter
  matcher learns how much each clue is worth, and goes live only if it beats the current matcher on documents it
  has never seen (95% vs 40% automated at 100% precision on the synthetic held-out set).
- **Orchestrated, not cron'd:** Airflow schedules the pipeline and the weekly retraining, retries failures and
  fails the run when a data-quality invariant breaks; engine workers do the work.
- **Content-addressed storage:** every file is stored once in MinIO (any S3 API) under its sha256.
- **Catalogued:** every run publishes datasets, schemas, owners, a glossary and lineage in DataHub's format;
  each document's own journey (source, object key, matcher version, decision) is one click away in the console.
- **Any source:** SharePoint, Google Drive, network shares or any MCP server, behind one small contract.
- **The matcher is replaceable:** the master list, scorer and thresholds are interfaces, so the same pipeline maps
  documents to tenants, assets, contracts or any other entity list.

## Architecture

The full design, with diagrams, the matching maths and the trade-offs, is in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

Ten long-running containers, seven of them our own services, plus one-shot `bootstrap` and `airflow-db` steps. Two
optional MCP servers (SharePoint, Google Drive) start with `--profile cloud`. Each service is its own folder under
`services/` with its own Dockerfile, package and README. The Python services share one library, `libs/core`, which holds the domain model
and the contracts between them. Airflow (not drawn) queues stages through the backend; the engine stores document
bytes in MinIO, from which the backend streams PDFs.

```
  public :8080 ──► website ──(/api/listings/* only)──┐        ┌── admin ◄── reviewers :8081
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
| `website` | `services/website` | Public listings SPA. Its nginx forwards `/api/listings/*` only, so admin routes do not exist on the public origin. |
| `admin` | `services/admin` | Review console: focus and batch review, documents, coverage, connectors, website editor, jobs, model, audit, system status, settings. Ctrl/⌘ K jumps anywhere. |
| `backend` | `services/backend` | FastAPI. Read models, review decisions, job enqueueing. Never runs pipeline code. Stateless, 2 workers. |
| `engine` | `services/engine` | Entity-resolution worker: sync, archive, extract, match, route, train, quality checks. Claims jobs (`FOR UPDATE SKIP LOCKED`, so `--scale engine=N` works) and heartbeats. Also runs the one-shot `bootstrap`. |
| `connectors` | `services/connectors` | MCP server over the document repositories (`list_sources`, `list_files`, `fetch_file`, `test_source`, `discover_server`). The only service with source access; one JSON log line per call. The engine reads sources through it. |
| `search` | `services/search` | Owns the OpenSearch index: listing search, full rebuild, per-property refresh. If it or OpenSearch is down, the backend answers from SQL. |
| `orchestrator` | `services/orchestrator` | Apache Airflow 3 with two DAGs: the pipeline every 15 minutes (sync and read, match, quality gate) and weekly retraining. Each task queues an engine job on the backend's internal API and waits for it. |
| `postgres` | `postgres:16-alpine` | System of record and the job queue (Airflow keeps its metadata in a separate database on the same server). |
| `minio` | MinIO (S3 API) | Original document bytes, stored once per sha256. The API streams PDFs from it. |
| `opensearch` | `opensearchproject/opensearch:2.19.1` | Typo-tolerant listing index (a rebuildable projection of Postgres). |

## Run it

Requires Docker Desktop.

```powershell
docker compose up -d --build        # or: scripts\run_demo.ps1
```

| URL | What |
|---|---|
| http://localhost:8080 | Public listings site |
| http://localhost:8081 | Admin console |
| http://localhost:8000/docs | API reference (OpenAPI) |
| http://localhost:8090 | Airflow: DAGs, runs, task logs |
| http://localhost:9001 | MinIO console (user `propdocs`, password from `PDR_S3_SECRET_KEY`) |

Reset the demo data at any time (about 6 seconds):

```powershell
docker compose run --rm -e PDR_FORCE_RESEED=1 bootstrap   # or: scripts\run_demo.ps1 -Reset
```

Stop it with `docker compose down` (keeps the data); add `-v` to delete the volumes too.

**Local development without Docker:** Python 3.11 and Node 22. Uses SQLite, SQL search and in-process jobs.
Same code, different settings.

```powershell
python -m pip install -r requirements-dev.txt   # every Python unit, editable
scripts\run_demo.ps1 -Local                     # website :5173, admin :5174, api :8000
```

**Checks** (run all three before a commit):

```powershell
python -m pytest -q        # every Python test, from the repository root
ruff check .               # lint
npm run typecheck          # both web apps and the shared UI kit
```

## Demo walkthrough

1. Website: open `19726 10th St SE`. It shows "Documents are being prepared".
2. Admin → Review queue (Focus): the brochure for that address was filed under `Google Drive - Marketing/Old`
   with no property code. Score 0.80, so it waits for a human. The PDF is beside the candidates; press `A` to approve.
3. Refresh the website: the brochure is listed, verified, and opens.
4. Batch mode: 50 per page, select all, bulk approve or discard.
5. Run second pass: re-scores the open queue with learned aliases and byte-identical copies of verified files.
6. Matching: which matcher is live and how it did on unseen documents, Retrain now, data-quality checks, and the
   settings an operator can change. Then Airflow (http://localhost:8090) for the DAG runs.
7. Audit log, System status.

## Platform (console → Settings, Connectors, Website editor)

- **Single sign-on, no broker:** Microsoft Entra ID and Google Workspace over OpenID Connect (authorization code +
  PKCE, nonce, id_token verified against the directory's JWKS, tenant / hosted-domain check). Paste the app
  registration, press *Test connection* (proves the client ID and secret without signing anyone in), then turn it on.
  *Access & people* switches the console to "sign-in required"; the first person to sign in becomes admin.
  Secrets are Fernet-encrypted with `PDR_SECRET_KEY` and never returned to the browser.
- **Plug-and-play connectors:** SharePoint (Graph, app-only), Google Drive (service account), a mounted network
  share, or **any MCP server**: *Discover tools* lists what it offers and, when it does not speak
  `list_files` / `fetch_file`, pre-fills an editable tool mapping. Server URLs pass an outbound guard (no cloud
  metadata, private hosts only by name). A connector can only be switched on after a test
  passes. Every read goes through the connectors MCP service and is logged (the *MCP call log*).
- **SharePoint and Google Drive MCP servers:** each provider also runs as its own MCP server
  (`docker compose --profile cloud up sharepoint-mcp gdrive-mcp`, ports 8301 / 8302), so a client can keep
  repository credentials inside their own network and connect PropDocs to it as "Any MCP server".
- **Platform MCP server:** `http://localhost:8000/platform/mcp` (streamable HTTP, Bearer token from Settings → MCP
  access). Read-only tools: `platform_health`, `search_properties`, `property_documents`, `review_queue`,
  `explain_document`. Point Claude or any MCP client at it; it can look and explain, never approve or publish.
  How to add a tool, a repository or your own MCP server: [`docs/MCP_GUIDE.md`](docs/MCP_GUIDE.md), with
  copy-ready templates in [`templates/mcp/`](templates/mcp/).
- **Website editor:** words and contact details of the public site, with a live preview, draft, publish, history and
  restore. Layout and brand stay fixed by design. Every change is in Settings → Change log.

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

## Layout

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
services/admin               review console (same stack, plus a cmdk command palette)
packages/shared              design tokens, UI primitives, API client and types for both frontends: a "lit surface"
                             language (depth from shadow stacks, not borders), Geist type, sonner toasts. The website
                             overrides the primary colour with the Northgate brand
templates/mcp                copy-ready starting points for a platform tool, a provider and a source server
tests/integration            cross-service tests (seed -> pipeline -> review -> publish through the API)
deploy/nginx                 shared nginx security headers
docs/ARCHITECTURE.md         how it all works: diagrams, matching maths, orchestration, scale, limits
docs/MCP_GUIDE.md            both MCP servers, how to add a tool or a repository, the security model
docs/SWAP_GUIDE.md           each piece, its interface, and what you would replace it with
site/                        the project page (static HTML), deployed to GitHub Pages by .github/workflows/pages.yml
AGENTS.md                    working rules for anyone (person or agent) changing this repository
```

## Path to production

- **Identity:** SSO is built in (above); set a random `PDR_SECRET_KEY`, `PDR_SESSION_COOKIE_SECURE=true` behind
  HTTPS, and turn on "sign-in required". Add four-eyes approval for sensitive document types.
- **Connectors:** the SharePoint and Drive providers do full listings today; switch them to Graph delta and Drive
  changes tokens for large libraries.
- **OCR:** add OCR for scans (ocrmypdf/Tesseract) at the existing `NO_TEXT_LAYER` plug point.
- **Semantic layer:** pgvector in the same Postgres for near-duplicate detection and retrieval, kept out of the
  match decision.
- **Catalogue:** the quality checks as DataHub assertions, and Airflow's DataHub plugin for task-level lineage.
- **Scale:** the engine is a horizontally scalable worker on a Postgres queue, ingest is batched and hash-incremental,
  and search is a projection that can be rebuilt at any time.
