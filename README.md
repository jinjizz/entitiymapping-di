<img src="docs/assets/logo.svg" width="72" height="72" alt="">

# PropDocs Resolver

**Entity resolution for documents.** PropDocs maps every file in an organisation's document repositories to the
real-world entity it belongs to (here, a building in the property master list), with a calibrated confidence, a
person in the loop for anything uncertain, and a full audit trail. Then it publishes only what is safe to publish.

[![Checks](https://github.com/jinjizz/entitiymapping-di/actions/workflows/checks.yml/badge.svg)](https://github.com/jinjizz/entitiymapping-di/actions/workflows/checks.yml)

[Project page](https://jinjizz.github.io/entitiymapping-di/) ·
[**Use your own documents**](docs/YOUR_DATA.md) ·
[Test the demo end to end](docs/USER_JOURNEY.md) ·
[Benchmark](docs/BENCHMARK.md) ·
[Architecture](docs/ARCHITECTURE.md) ·
[Design decisions](docs/DECISIONS.md) ·
[Handoff](docs/HANDOFF.md) ·
[Security](docs/SECURITY.md) ·
[Operations](docs/OPERATIONS.md) ·
[Kubernetes](docs/KUBERNETES.md) ·
[Enterprise readiness](docs/ENTERPRISE_READINESS.md) ·
[MCP guide](docs/MCP_GUIDE.md) ·
[Swap guide](docs/SWAP_GUIDE.md)

> Demonstration build for a fictional company, Northgate Industrial. Properties are sampled from a public dataset;
> addresses, codes and the whole document corpus are synthetic and built to break the matcher.

## Contents

- [The problem](#the-problem)
- [Does it work?](#does-it-work)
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

The hard part is not matching a clean address. It is that a lease names several: the building, the landlord's
office, the tenant's old warehouse, a comparable down the road. A fuzzy matcher finds them all and picks one. PropDocs
works out **whose address each one is**, and asks a person when it cannot tell.

**Connect → Resolve → Review → Publish.** Nothing reaches the public site without either a match above a calibrated
threshold or a person's approval. The rule is enforced server-side and monitored as a hard-zero invariant.

## Does it work?

3,800 synthetic documents of 19 kinds, 1,500 buildings, and wording never used to tune the matcher:

| | Filed without a person | Filed wrong |
|---|---|---|
| Fixed rules | 15% | 0 |
| Learned matcher, first day, wording it has never met | 35% | 0 of 848 |
| The same after 285 reviewed documents in that wording | 83% | 0 |
| After 570 | 89% | 0 |

On first contact with that wording the matcher filed 5 of 1,131 wrongly; two later safety changes, prompted by other
tests, gave the table above. Zero wrong in 848 proves at least 99.7% precision on this set, with 95% confidence. In between, at 95 reviewed
documents, it filed 3 wrongly out of about 1,500. It is a synthetic test by the same people who built the matcher; the
[full report](docs/BENCHMARK.md) says what it does not show. Your real number comes from the
[spot checks](docs/YOUR_DATA.md#5-the-first-two-weeks) the console asks your team to do.

Matching one document takes a few milliseconds against 100,000 buildings on one CPU core. More engine workers share a run.

## Quick start

Requires Docker Desktop. This starts the demo; for your own documents follow [docs/YOUR_DATA.md](docs/YOUR_DATA.md).

```powershell
docker compose up -d --build                              # about 3 minutes the first time
docker compose run --rm -e PDR_FORCE_RESEED=1 bootstrap    # reset the demo data at any time (about 15 seconds)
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

Everything here is a throwaway default for the local demo, already visible in `docker-compose.yml`. Replace every value
before running anywhere shared; the note below does it in one command.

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
| Airflow | http://localhost:8090 | none | Demo mode: every visitor is an administrator. Give it a password in **Settings → Configuration → Runs and Airflow** |
| PostgreSQL | inside Docker only: `docker compose exec postgres psql -U propdocs propdocs` | `propdocs` | `propdocs` |
| Airflow → backend | internal service token | | `dev-only-orchestrator-token-change-me` (`PDR_SERVICE_TOKEN`) |
| Secret encryption | | | `dev-only-propdocs-demo-secret-change-me` (`PDR_SECRET_KEY`) |

Microsoft and Google sign-in start switched off; an administrator sets them up in **Settings → Sign-in**.
Access keys for AI tools are created in **Settings → AI tools** and shown once.

> Anywhere shared, run `python scripts/new_env.py https://<console address>`. It writes a `.env` with random secrets and
> `PDR_ENVIRONMENT=production`, which refuses to start with any value from this table and always requires sign-in.

## Who uses it

| Who | Where | What they do |
|---|---|---|
| Visitors (tenants, brokers) | Website, :8080 | Search buildings, open verified documents, send an enquiry or book a tour |
| Administrator | Console, :8081 | Everything, plus the activity log, system health (every service and whether it works), company sign-in, people and access keys |
| Documents team | Console, :8081 | Review, documents, properties, runs, sources and matching |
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
2. **Documents team:** Home says 115 documents need a decision. In Review, that building's brochure
   scored 0.80 (it sat in an old marketing folder with no code). Approve it; the website shows it at once.
3. **Properties:** the building now lists the brochure, readable in a small viewer. Other buildings suggest waiting
   documents to attach with one click; leases attach but stay internal.
4. **Runs and Sources:** follow a run step by step, start one, pause the Airflow schedule; test a source and read every
   call it made.
5. **Website team:** edit the home page by clicking it, review before and after, publish, restore a version, then
   answer an enquiry sent from the website.
6. **Administrator:** see the approval under Activity, open System health (Postgres, MinIO, OpenSearch, Airflow,
   sources and sign-in at a glance), set up company sign-in, and let the matcher learn: the queue drops to about 20 while nothing unapproved goes public.

## How it works

```
 1 Collect   connectors read SharePoint, Google Drive, shared folders or any MCP server (read-only, every call logged)
 2 Read      the engine stores each file once by content hash and pulls out its text; scans go through OCR
 3 Match     each document is scored against the buildings it shares evidence with, and each address is labelled:
             the subject, somebody else's, or unexplained
 4 Decide    a confident, explained match is filed automatically; anything less waits for a person
 5 Publish   the website shows only documents that passed step 4, and every decision is in the activity log
 6 Learn     reviewer decisions become aliases and training labels; a better matcher goes live only if it wins
 7 Measure   one automatic filing in twenty is picked at random for a person to confirm: the real error rate
```

**Built to scale**

- **Blocking, not brute force:** each document is compared only with buildings sharing a code (exact or one typo away),
  parcel, alias, house number and street, or postcode. Every rule is an index lookup: a list 100 times longer costs
  about 6 times more per document, not 100.
- **Incremental by content hash:** unchanged files are never re-read; byte-identical copies inherit a verified match.
- **Workers share a run and may die:** large jobs are cut into parts that any idle worker takes from the Postgres queue.
  Leases and fencing hand over the work of a crashed worker; a test kills one mid-run and checks that every document
  was still decided exactly once.
- **Learns from people:** every correction becomes a scoped alias and a training label. A Fellegi-Sunter model learns
  how much each clue is worth, and a small classifier over the words around an address learns whose it is. Both go
  live only if they beat the current matcher on documents they have never seen.
- **Orchestrated, not cron'd:** Airflow schedules the pipeline and weekly retraining, retries failures and fails the
  run when a data-quality invariant breaks; engine workers do the work.
- **Content-addressed storage:** every file is stored once in MinIO (any S3 API) under its sha256.
- **Catalogued:** every run publishes datasets, schemas, owners, a glossary and lineage in DataHub's format.
- **Replaceable matcher:** the master list, scorer and thresholds are interfaces, so the same pipeline maps
  documents to tenants, assets, contracts or any other entity list.

## Architecture

The full design, with diagrams, the matching maths and the trade-offs, is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

Eleven long-running containers, seven of them our own services, plus one-shot `bootstrap` and `airflow-db` steps. Two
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
| `admin` | `services/admin` | Staff console, filtered by role, on a computer or a phone: home, review, documents, properties, website editor, enquiries, runs, sources, matching, activity, system health, settings and a help centre. Ctrl/⌘ K jumps anywhere. |
| `backend` | `services/backend` | FastAPI. Read models, review decisions, job enqueueing. Never runs pipeline code. Stateless, 2 workers. |
| `engine` | `services/engine` | Entity-resolution worker: sync, archive, extract (with OCR), match, route, train, quality checks. Claims jobs and parts of jobs on leases, so `--scale engine=N` shares the work. Also runs the one-shot `bootstrap`. |
| `connectors` | `services/connectors` | MCP server over the document repositories (`list_sources`, `list_files`, `fetch_file`, `test_source`, `discover_server`). The only service with source access; one JSON log line per call. The engine reads sources through it. |
| `search` | `services/search` | Owns the OpenSearch index: listing search, full rebuild, per-property refresh. If it or OpenSearch is down, the backend answers from SQL. |
| `orchestrator` | `services/orchestrator` | Apache Airflow 3 with two DAGs: the pipeline every 15 minutes (sync and read, match, quality gate) and weekly retraining. Each task queues an engine job on the backend's internal API and waits for it. |
| `postgres` | `postgres:16-alpine` | System of record and the job queue (Airflow keeps its metadata in a separate database on the same server). |
| `minio` | MinIO (S3 API) | Original document bytes, stored once per sha256. The API streams PDFs from it. |
| `cache` | `valkey/valkey:8-alpine` | Optional: website answers and request limits, shared by every backend. Without it everything still works. |
| `opensearch` | `opensearchproject/opensearch:2.19.9` | Typo-tolerant listing index (a rebuildable projection of Postgres). |

## The console

| Page | Who | What it does |
|---|---|---|
| Home | everyone | What needs you, most urgent first, each line opening the place to deal with it; the last run step by step; four numbers; a 14-day decision trend |
| Review | admin, documents team | Uncertain matches with the PDF, the likely buildings and the evidence in sentences, unlikely ones folded away; a *Double-check* lane to confirm a random share of automatic filings; one document can be filed under several buildings |
| Documents | admin, documents team | Every file, its status, and where it is filed (or *Maybe*, when that is only a suggestion) |
| Properties | everyone | Every building, filtered by state (no public documents, documents waiting, hidden), city, or a document type it has or is missing, and sorted by what needs attention; add, edit or hide; read documents in a small viewer; attach suggested ones |
| Sources | admin, documents team | Each source with its status and test; *Read log* of every read |
| Runs | admin, documents team | Each run as four steps with what every step did; what went wrong and what to do; run now, pause. The same page with Airflow or without it |
| Matching | admin, documents team | *Results* (how often it is right on your documents, learning, safety checks), *How it decides*, *Settings*, and calibration for analysts |
| Website editor, Enquiries | admin, website team | Edit and publish the public site; answer enquiries |
| Activity, System health, Settings | admin | Every decision as a sentence; whether each service works; sign-in, people and access keys |

The **?** beside a page's title says what the page is for, what you can do and who uses it; **Help** holds the same guides
and what each role can do. Everything works on a phone. Lists are paged, views and filters are kept in the address, the
menu folds to icons (Ctrl+B), and Ctrl/⌘ K jumps anywhere.

## Platform features

- **Single sign-on, no broker:** Microsoft Entra ID, Google Workspace and any other directory over OpenID Connect (code +
  PKCE, nonce, id_token verified against the directory's JWKS, tenant / hosted-domain check) or SAML 2.0. Paste the app
  registration, press *Test connection* (proves the client ID and secret without signing anyone in), then turn it on.
  *Settings → People* switches the console to "sign-in required"; the first person to sign in becomes admin.
  Secrets are Fernet-encrypted with `PDR_SECRET_KEY` and never returned to the browser.
- **Second step at sign-in:** an authenticator app with recovery codes, for nobody, administrators or everyone; skipped when
  the directory already checked one. **Sessions** live in the database, so signing out, a new role or a deactivated
  account works at once. **SCIM** lets the directory add and remove people.
- **Made to run in numbers:** a Helm chart with autoscaling, a shared cache, requests that are safe to repeat, metrics and
  alerts, and backups with a tested restore ([Kubernetes](docs/KUBERNETES.md), [operations](docs/OPERATIONS.md)).
- **Plug-and-play connectors:** SharePoint (Graph, app-only), Google Drive (service account), a mounted network
  share, or **any MCP server**: *Discover tools* lists what it offers and, when it does not speak
  `list_files` / `fetch_file`, pre-fills an editable tool mapping. Server URLs pass an outbound guard (no cloud
  metadata, private hosts only by name). A connector can only be switched on after a test
  passes. Every read goes through the connectors MCP service and is logged (*Sources → Read log*).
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
- **Configuration without a deploy:** schedules, the Airflow password, storage, search, DataHub, scan languages and addresses
  are set in *Settings → Configuration*, tested before they are saved. Thresholds and timings are in *Matching → Settings*.

## Security

- **Publishing is a hard rule.** Only a calibrated match or a person's approval publishes, and only public document
  types (brochures, flyers, plans, photos). Monitored as a hard zero on Home and in the quality gate.
- **Roles on the server.** Every console router has an area guard; hiding a page is a convenience, not the control.
- **The database is a second barrier.** Row-level security hides everything unpublished from the website's own login, and the
  history can only be added to. More in [docs/SECURITY.md](docs/SECURITY.md).
- **Sources are read-only and isolated.** Only `connectors` holds repository credentials; both MCP servers expose
  read-only tools only, enforced by contract tests. Remote MCP URLs pass an egress guard.
- **Secrets** are encrypted at rest (`propdocs_core.crypto`) and never returned to the browser. Changing the address a
  secret is sent to asks for the secret again, so it cannot be redirected to somebody else's server.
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

That is the rule matcher (`rules-v2`). The learned matcher scores the same candidate pairs with Fellegi-Sunter
match weights (`log2(m/u)` per signal level, learned from reviewer decisions) and calibrates its own threshold;
it goes live only through a champion/challenger comparison on held-out documents. Every decision records the
matcher and policy version. Details: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md#entity-resolution).

**A high score is not enough.** Whichever matcher is live, these always go to a person (`matching/router.py`):

| The document | Because |
|---|---|
| names another of our buildings and nothing says why | it may be the landlord's office, or a lease for both |
| has an address, but nothing says it is the subject | it may be a letterhead |
| points to a building only through its folder | files are saved in the wrong folder all the time |
| names several buildings as its subject | one person decides, and can file it under all of them |
| is a scan the reader was not sure about | a misread digit is another building |

**Whose address is it?** Labels decide first ("Premises:", "Landlord:", "notices to"). Where there is none, a small
model trained on your reviewers' decisions reads the words around the address, and says nothing about wording it has not
met. More in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md#entity-resolution) and [`docs/DECISIONS.md`](docs/DECISIONS.md).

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
  - image-only scans, three in four of them readable by OCR
  - truncated uploads
  - HTML saved as `.pdf`
  - extensionless PDFs
  - byte-identical duplicates across sources

  The hidden ground truth lets the engine be measured, not just demoed.

## Configuration

Almost everything is set in the console, under **Settings → Configuration** (administrators). Each part is tested before it
is saved, applies within seconds without a restart, is written to the history, and can be put back to the installed value.
Passwords and tokens are stored encrypted and never shown again.

| In the console | What it covers |
|---|---|
| Organisation | Your name, and the addresses of the console, the website and the API |
| Runs and Airflow | How often sources are checked, when the matcher learns, Airflow or the built-in timer, Airflow's address and password |
| Document storage | MinIO, any S3 service, a folder, or no copies. Files are copied to a new store on the next run |
| Reading scans | On or off, and the languages |
| Website search | OpenSearch, or the database |
| Data catalogue | DataHub's address and token |
| Security | Whether a second step is asked at sign-in, and of whom |
| Demo sign-in | Off as soon as a real administrator can sign in; the console refuses to lock everyone out |

What is needed before the console can open stays in `.env` (`python scripts/new_env.py` writes one with random secrets):

| Variable | Why it cannot move |
|---|---|
| `PDR_DATABASE_URL` | the console's settings are kept in this database |
| `PDR_SECRET_KEY` | it encrypts the stored passwords, so it must not lie next to them |
| `PDR_SERVICE_TOKEN` | the services prove who they are with it before they get any configuration |
| `PDR_ENVIRONMENT`, `PDR_SESSION_COOKIE_SECURE` | `production` refuses demo secrets; nobody should be able to click that away |
| `PDR_DEMO_DATA`, `PDR_MASTER_LIST_PATH` | read once, when an empty database is filled |
| `OCR_PACKAGES` | languages are installed into the image; the console then offers them |

Every console value also has a `PDR_*` variable (`libs/core/propdocs_core/config.py`). It is the installed value: used until
someone changes it in the console.

How documents are matched (thresholds, timings, session length) lives in `TUNABLES`
(`libs/core/propdocs_core/runtime.py`) and is edited in *Matching → Settings*, range-checked and recorded.

## Development and tests

**Without Docker:** Python 3.11 and Node 22 or newer (the images use 26). Uses SQLite, SQL search and in-process jobs; same code, different settings.

```powershell
python -m pip install -r requirements-dev.txt   # every Python unit, editable
scripts\run_demo.ps1 -Local                     # website :5173, admin :5174, api :8000; Linux and macOS: bash scripts/dev.sh
```

**Checks** (all three must pass before a commit; see [AGENTS.md](AGENTS.md) for the working rules):

```powershell
python -m pytest -q        # every Python test, from the repository root
ruff check .               # lint
npm run typecheck          # both web apps and the shared UI kit
python -m propdocs_engine.benchmark.run --gate   # after any change to matching (about 3 minutes)
```

GitHub runs all of it on every push to `main`, with the tests on SQLite and on Postgres, checks the Kubernetes chart, scans for
known weaknesses, and starts the whole stack in Docker, destroys it and restores it from its backup.

The test suite seeds the synthetic corpus and drives the real API: the pipeline end to end, the
publish invariant, review and properties flows, roles and area guards, sessions, the second step, SAML, row-level security, idempotency, MCP read-only contracts, runs with and without Airflow, configuration from the console, the
figures on Home, sign-in and the website editor. For a manual pass, follow [docs/USER_JOURNEY.md](docs/USER_JOURNEY.md).

## Repository layout

```
libs/core/propdocs_core      shared library: settings, constants, db, ORM models, connectors, text normalisation,
                             publication policy, job-queue contract, migrations, production checks, spot checks,
                             database rules, cache, idempotency, service token, metrics
services/backend             propdocs_api: routes, schemas, queries, review decisions, metrics, evaluation, sign-in and sessions
services/engine              propdocs_engine: worker, queue, pipeline (ingest, resolve, train, quality), pdf and OCR,
                             matching (rules, Fellegi-Sunter, address roles), benchmark, master list import, seed, cli
services/orchestrator        Airflow image, its DAGs (pipeline, learning) and the supervisor that sets it up from the console;
                             talks to the engine only through jobs
services/search              propdocs_search: FastAPI facade over the OpenSearch index
services/connectors          propdocs_connectors: MCP server exposing the document repositories
services/website             public listings (React 19, Vite, Tailwind v4, TanStack Query)
services/admin               staff console (same stack, plus a cmdk command palette, role-based navigation and a
                             help centre in src/help/knowledge.ts)
packages/shared              design tokens, UI primitives, API client and types for both frontends: a "lit surface"
                             language (depth from shadow stacks, not borders), Geist type, sonner toasts. The website
                             overrides the primary colour with the Northgate brand
examples/buildings.csv       the smallest useful master list
templates/mcp                copy-ready starting points for a platform tool, a provider and a source server
tests/integration            cross-service tests (seed -> pipeline -> review -> publish through the API)
deploy/helm/propdocs         the Kubernetes chart, with its alerts
deploy/kind                  the chart on a small cluster on your computer
deploy/caddy, deploy/nginx   HTTPS for Docker; security headers
deploy/postgres              the two database logins of a production installation
scripts/                     new_env (first .env), backup, restore, lock (Python versions), load/ (load test)
constraints.txt              every Python package at the version the tests ran with
docs/SECURITY.md             what protects what, for a security review
docs/OPERATIONS.md           HTTPS, alerts, backup and restore, upgrades, keys, more load
docs/KUBERNETES.md           install, scale, restore, and what was tried on a real cluster
docs/ENTERPRISE_READINESS.md what an enterprise review found missing, what was built, measured numbers
docs/YOUR_DATA.md            from a CSV of your buildings to your first matched documents
docs/HANDOFF.md              state of play, running it, what to watch, when things go wrong, what is next
docs/DECISIONS.md            why it is built this way, with sources
docs/BENCHMARK.md            how well it matches, generated by the benchmark
docs/USER_JOURNEY.md         a guided end-to-end test of the platform, with expected results
docs/ARCHITECTURE.md         how it all works: diagrams, matching maths, orchestration, scale, limits
docs/MCP_GUIDE.md            both MCP servers, how to add a tool or a repository, the security model
docs/SWAP_GUIDE.md           each piece, its interface, and what you would replace it with
site/                        the project page (static HTML, a question-and-answer guide, no tracking), deployed to GitHub Pages by .github/workflows/pages.yml
AGENTS.md                    working rules for anyone (person or agent) changing this repository; CLAUDE.md points to it
.claude/settings.json        prepares a Claude Code cloud session (scripts/session_setup.sh)
```

## Honest limits

- **It has not met a real document yet.** The corpus, the labels and the benchmark are synthetic. The spot checks exist
  to replace these numbers with yours.
- SharePoint and Google Drive are tested against recorded responses, not a live tenant, and every sync lists all files.
  Unchanged files are not downloaded again, but very large libraries need delta queries.
- OCR handles printed text. Handwriting, stamps over text and complex tables need a stronger reader.
- Address roles know English labels. Other languages work through learning, or by adding words to one file.
- Airflow runs as one container, and is optional: the engine keeps the schedule by itself.
- Company sign-in, SCIM and the chart were tested against stand-ins, not a live directory or a real cloud
  ([what was never tried](docs/HANDOFF.md#built-but-never-tried-for-real)).

## Path to production

[docs/YOUR_DATA.md](docs/YOUR_DATA.md) covers the setup and [docs/HANDOFF.md](docs/HANDOFF.md) the running. What is left
for your platform team:

- **Your names, your directory, your cluster:** HTTPS, backups and alerts are ready ([docs/OPERATIONS.md](docs/OPERATIONS.md));
  they need your addresses and someone who reads the alerts.
- **A penetration test** by someone else.
- **Delta sync** for libraries with hundreds of thousands of files.
- **Four-eyes approval** for sensitive document types, if your auditors ask.

## License

Code and documentation are open source under the [Apache License 2.0](LICENSE). Bundled photographs, logos and the
sample dataset keep their own licences; see [NOTICE](NOTICE).
