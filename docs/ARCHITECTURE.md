# Architecture

How PropDocs works, end to end: what each part does, why it is built that way, and where its limits are.
`README.md` covers running it; `docs/SWAP_GUIDE.md` covers replacing parts; `docs/MCP_GUIDE.md` covers the MCP
servers.

## The problem in one paragraph

An organisation keeps a master list of entities (here: properties) and, separately, thousands of documents about
them spread across SharePoint, Google Drive and file shares. File names are inconsistent, codes are mistyped,
scans have no text, copies live in two places, and some files sit in the wrong folder. PropDocs links every
document to the entity it is about, publishes only links that are either statistically safe or confirmed by a
person, and keeps a record of who or what decided each link, with which model and which thresholds.

This is **entity resolution** (also called record linkage): deciding which records refer to the same real-world
thing. Here one side is a clean master list and the other is messy documents.

## System at a glance

```mermaid
flowchart LR
  subgraph Sources
    SP[SharePoint]
    GD[Google Drive]
    FS[File shares]
    MCP[Any MCP server]
  end
  subgraph Platform
    CON[connectors<br/>MCP, read-only]
    ENG[engine workers<br/>extract · match · route]
    AF[Airflow<br/>schedule · retries · history]
    API[backend API]
    PG[(Postgres<br/>system of record + job queue)]
    S3[(MinIO<br/>document bytes by sha256)]
    SRCH[search service]
    OS[(OpenSearch<br/>listing index)]
  end
  subgraph People
    ADM[admin console<br/>administrator, documents team, website team]
    WEB[public website]
  end
  SP & GD & FS & MCP --> CON --> ENG
  AF -- queue stage --> API -- JOBS --> PG
  ENG -- claim job --> PG
  ENG -- write once --> S3
  ENG -- results --> PG
  API --> PG
  API -- stream PDF --> S3
  API --> SRCH --> OS
  ADM --> API
  WEB -- /api/listings only --> API
```

| Service | Runs as | Owns |
|---|---|---|
| `connectors` | MCP server | All access to document repositories. Lists and fetches files; logs every call. Nothing else holds source credentials. |
| `engine` | 1..N workers | The pipeline: sync, archive, extract, match, route, train, check. Claims jobs from the queue. |
| `airflow` | Airflow 3 (standalone) | When and in what order stages run, retries, run history, the failing quality gate. |
| `backend` | FastAPI, stateless | Read models, review decisions, settings, the internal API for Airflow. Never runs pipeline code. |
| `postgres` | Postgres 16 | Every record and every decision; the job queue; Airflow's metadata (separate database). |
| `minio` | MinIO (S3 API) | Original document bytes, stored once per content hash. |
| `search` + `opensearch` | FastAPI + OpenSearch | A typo-tolerant listing index, rebuilt from Postgres at any time. |
| `admin`, `website` | nginx + React | The role-based staff console; the public website (search, markets, building pages, about, contact). |

## The life of one document

```mermaid
sequenceDiagram
  participant AF as Airflow
  participant API as backend
  participant Q as Postgres (JOBS)
  participant E as engine
  participant C as connectors
  participant S as MinIO
  AF->>API: POST /internal/jobs/INGEST
  API->>Q: insert QUEUED job
  E->>Q: claim (FOR UPDATE SKIP LOCKED)
  E->>C: list_files(source)
  C-->>E: path, size, sha256
  E->>C: fetch_file (new or changed sha256 only)
  E->>S: put documents/ab/cd/<sha256>.pdf (skipped if present)
  E->>E: extract text, classify type
  E->>Q: job SUCCEEDED
  AF->>API: poll job, then queue RESOLVE
  E->>E: block → compare → score → route
  E->>Q: candidates, assignment, audit row (model + policy version)
  AF->>API: queue QUALITY
  E->>Q: checks; a blocking failure fails the job and the Airflow run
```

1. **Sync.** Each source is listed. A file is new, changed (different sha256), unchanged (skipped) or gone (its
   document is revoked from the public site at once).
2. **Archive.** The bytes go to MinIO under their sha256. The same file in two sources is stored once. The key
   never changes for the same bytes, so a stored object can never be stale.
3. **Extract.** Text and page count, with two PDF backends in fallback order, and a document type from the name
   and the text. Unreadable files are kept and marked, not dropped.
4. **Match.** See [Entity resolution](#entity-resolution).
5. **Route.** Confident and clearly ahead of the runner-up: auto-accepted. Plausible or too close to call: a person
   decides. Implausible: set aside, kept for audit. Two accepted documents of an exclusive type (two current
   leases) on one property: a conflict, unless the newer one declares itself a successor with a later date.
6. **Review.** A reviewer approves, corrects or discards. Each correction becomes an alias scoped to the
   document type, so the next similar file matches on its own, and a training label for the matcher.
7. **Publish.** An assignment is public only if accepted (calibrated or human), of a public document type and not
   superseded. This rule is one function, `libs/core/propdocs_core/publish.py`, and a blocking quality check.

## Orchestration: Airflow and the engine

The two are layered, not duplicated:

| | Airflow | Engine workers |
|---|---|---|
| Decides | when a stage runs, in what order, what to retry | how a stage runs |
| Knows | DAGs, schedules, run history, failures | PDFs, matching, the database |
| Scales by | more Airflow components (Helm chart, Celery or Kubernetes executor) | `docker compose up --scale engine=N` |
| Talks to the other through | `POST /internal/jobs/{kind}` and `GET /internal/jobs/{id}`, with a service token | the `JOBS` table |

**DAGs** (`services/orchestrator/dags`):

- `propdocs_pipeline`, every 15 minutes: `sync_and_read_documents` → `match_to_properties` → `quality_gate`.
- `propdocs_learning`, weekly: `train_and_evaluate` → `quality_gate`.

Each task queues one engine job and waits for it. Airflow never imports PropDocs code, so the engine can change
freely behind the job contract (a kind in; a status, a message and a structured result out). The console's "Run
pipeline" button and the CLI use the same queue, so a manual run and a scheduled run behave identically.

With `PDR_SCHEDULER=airflow` the engine stops scheduling itself. Without Airflow (`PDR_SCHEDULER=engine`, the
default outside Docker), the worker queues a sync every `SYNC_INTERVAL_SECONDS`, so small deployments need
nothing else.

**Why a Postgres queue and not a message broker:** jobs are few and long (minutes), they need durable state the
console can show (progress, result), and `FOR UPDATE SKIP LOCKED` gives exactly-once claiming across any number
of workers. A broker would add a service without adding a guarantee. Fine-grained work (one message per file) is
the point at which a broker pays off; see [Scale](#scale).

## Storage

| Store | Holds | Rebuildable from |
|---|---|---|
| Postgres | properties, documents, candidates, assignments, aliases, audit log, jobs, model registry, settings, connections, users | backups (it is the system of record) |
| MinIO | original document bytes, `documents/<2>/<2>/<sha256>.pdf` | the sources (re-sync and archive) |
| OpenSearch | the listing search index | Postgres (`rebuild` on the search service) |

The API streams a PDF from MinIO when it holds the bytes and falls back to the source otherwise (between a sync
and the archive step, or with storage switched off). Responses say which with `X-Served-From`. Every write checks
the digest, so a truncated download can never be stored under the wrong key. `PDR_OBJECT_STORE` selects `s3`
(MinIO, AWS S3, R2, any S3 API), `local` (a directory with the same layout) or `none`.

Schema changes are additive: new columns are nullable and are added on start-up (`add_missing_columns` in
`libs/core/propdocs_core/db.py`). Renames or type changes need a migration tool such as Alembic.

## Entity resolution

### 1. Blocking: which pairs are worth comparing

Comparing every document with every property costs documents × properties. Instead a document is compared only
with properties it shares evidence with: a property code or parcel number found in it (exact or one edit away), a
learned alias, or a postcode. Cost grows with evidence, not with the size of the master list. A document with no
evidence at all falls back to the whole list and is almost always routed to a person.

### 2. Comparison: what each pair looks like

For each candidate pair the engine records features, then a **comparison vector**, one level per signal:

| Signal | Levels (strongest first) |
|---|---|
| Property code | exact in file name or folder · exact in text · parcel number · one edit away · none |
| Street address | similarity ≥ 0.95 · ≥ 0.75 · ≥ 0.50 · ≥ 0.25 · lower |
| Postcode | same · different · *absent* |
| Learned alias | reviewer-confirmed alias · none |

Address similarity is a fuzzy partial alignment (RapidFuzz) of the normalised address inside the normalised
document text. Normalisation maps street suffixes and directionals to USPS short forms and drops noise words such
as "final" or "scan", so "2326 Commerce Rd NE" and "2326 Commerce Road Northeast" agree. A missing house number
cuts the score, because a street name alone is weak evidence.

### 3. Scoring: two matchers, one live

**Rule matcher** (`rules-v1`, `matching/scorer.py`): hand-set weights (an exact code is worth more than an
address). It needs no data, so it runs from day one.

**Probabilistic matcher** (`matching/fellegi_sunter.py`): the Fellegi-Sunter model, the theory behind record-linkage
tools such as Splink. For every level it learns two probabilities:

- `m` = P(level | the pair is a true match)
- `u` = P(level | the pair is not a match)

The level's **match weight** is `log2(m / u)` bits. A pair's total is the prior, `log2(λ / (1 − λ))`, plus the
weight of each level, and the match probability is `2^w / (1 + 2^w)`. An absent signal adds 0 bits: missing
evidence counts neither for nor against. Every candidate stores its per-signal breakdown, so any decision can
be explained signal by signal.

Training (`pipeline/train.py`):

1. `u` from random document/property pairs, which are almost all non-matches.
2. `m` and `λ` from labelled pairs when there are at least 30: reviewer decisions in production, the hidden
   ground truth in the demo. With fewer labels, expectation-maximisation over the blocked pairs is the fallback.
   Labels win because EM can latch onto the blocking key: pairs are blocked on postcode, so nearly every candidate
   "agrees" on it, and EM may learn "same postcode" as the definition of a match. We saw exactly that on the demo
   corpus.
3. A threshold is **calibrated**: the lowest score at which precision on the calibration split is at least 99%.
   It is chosen over the observed scores, because probabilities crowd just below 1.0 where a fixed 0.01 grid
   cannot separate them.

### 4. Champion / challenger

A fixed ~20% of documents (by a hash of their path) is held out. It is never used for fitting or for choosing a
threshold. A newly trained model (the challenger) and the live matcher (the champion) are both scored on it at
their own calibrated thresholds. The challenger goes live only if it automates more held-out documents without
falling below the champion's precision or 99%. Either way, both results are stored in `MATCH_MODELS`, so a
decision not to promote is visible too.

Exactly one matcher is live. Every engine decision in `AUDIT_LOG` records the matcher version (`rules-v1` or
`fs-<hash>`) and the routing-policy version (a hash of the thresholds). An audit can therefore say which model,
with which weights and thresholds, made a decision, months later and after retraining. Rolling back to the rules
is one click in the console, and it re-scores only the open queue; accepted decisions are never silently changed.

**On the synthetic corpus** (300 files designed to break the matcher, 69 held out): the rule matcher automates
40% of held-out matchable documents at 100% precision; the trained Fellegi-Sunter matcher automates 95% at 100%
precision. The corpus is small and synthetic, so treat these numbers as evidence the loop works, not as a
production result. In production the same comparison runs on reviewer decisions.

### 5. What vectors are, and are not, used for

Embeddings and a vector store are planned for near-duplicate detection (same document, different bytes) and for
retrieval on the listing side. They are deliberately **not** a matching signal: matching stays deterministic,
fuzzy and probabilistic, so every decision has an explanation a reviewer can check. If vectors are later used to
*suggest* candidates when blocking finds none, those candidates still go through the same scorer and the same
calibrated threshold.

## Human in the loop

Reviewers are property managers, not data scientists. The review screen shows, for each suggested property:

- a band in words: *Strong match*, *Needs a look*, *Two properties fit*, *Conflicts with its folder*, *Weak match*;
- the sentences that decide it, for example "Saved in *property A*'s folder, but the address inside matches
  *property B*";
- the PDF beside it, and Approve, Assign another, Discard.

Scores, bits and thresholds are behind **Why this match**, for whoever tunes the matcher. A number on screen
invites over-trust ("0.87 out of what?"); the reviewer's real question is whether the PDF belongs to the
property. The machine ranks; the person confirms. Each candidate shows the building's photo; pointing at its name
opens a card with the key facts and a link to the property.

The same decision can start from the other side. A property's panel lists its documents (each readable in a small
viewer) and the waiting documents whose best candidate is this building; **Attach** files one through the same
`review.assign()` path, so it counts as a person's approval and only public document types are published.

## The console

One app, three roles, every page guarded on the server by area (`identity/roles.py`) and described in plain words in
`services/admin/src/help/knowledge.ts`, which feeds both *About this page* and the Help centre.

| Page | Who | What it is for |
|---|---|---|
| Overview | everyone | Four KPIs (listings with documents, share filed without a person, waiting for a person, enquiries), the publish invariant, and tabs for the five-step process, breakdowns and activity. Every figure is a count (`services/executive.py`) |
| Review queue, Documents | admin, documents team | Decide uncertain matches; every document with its journey |
| Properties | everyone | Filter by state, city and document type present or missing; add, edit or hide buildings; read, attach and see suggested documents |
| Connections, Runs, Matching | admin, documents team | Sources and their read log; engine jobs and the Airflow schedule; the matcher, its settings and calibration |
| Website editor, Enquiries | admin, website team | Edit the public site like a document and publish; answer enquiries |
| Activity log, Platform, Settings | admin | Every decision; every service's logo, purpose and health; sign-in, people and access keys |

Conventions: lists are paged on the server with the controls above the list, pages with several views use tabs
kept in the address (`?tab=`), and the sidebar folds to icons (Ctrl+B).

## Data quality

`QUALITY` runs after every pipeline run (`pipeline/quality.py`) and reports in sentences:

| Check | Severity | Passes when |
|---|---|---|
| Only approved documents are public | blocking | no public document lacks a calibrated match or a human approval |
| Each document belongs to one property | blocking | no document has two assignments |
| Unreadable files | warning | at most 10% of files fail extraction |
| Documents waiting for a person | warning | at most 35% wait for review (above that, retrain) |
| Files kept in object storage | warning | at least 99% of a 200-file sample is archived |
| Sources synced recently | warning | every enabled source synced within three sync intervals |

A blocking failure fails the job, so the Airflow run turns red where the whole team can see it.

## Metadata catalogue (DataHub)

After the quality gate, the pipeline DAG runs `publish_metadata` (the `CATALOG` job, `propdocs_engine/catalog.py`).
It describes the platform in DataHub's own wire format, Metadata Change Proposals:

- **Datasets:** each document repository, the object store, nine Postgres tables, the listing index and the public
  listings, each with a description, a technical owner and custom properties (file counts, last sync, rows).
- **Schemas:** generated from the ORM models, so the catalogue cannot drift from the database.
- **Row counts** as dataset profiles, refreshed every run.
- **Glossary:** Property, Document, Match, Match confidence, Human approval, attached to the tables they describe.
- **Lineage:** repositories → object store → `DOCUMENTS` → `MATCH_CANDIDATES` (with `PROPERTIES`, `ALIASES`,
  `MATCH_MODELS`) → `ASSIGNMENTS` (with human decisions from `AUDIT_LOG`) → listing index → public listings.

The proposals are sent to DataHub's metadata service when `PDR_DATAHUB_GMS_URL` is set, and are always written to
`PDR_CATALOG_FILE`, which `datahub ingest` can load into any DataHub later. Every aspect is an upsert, so running it
on every pipeline run is safe.

Individual PDFs are deliberately not catalogue entities. At enterprise scale that would be millions of entities
nobody browses. Per-document lineage (source path, object key, matcher and policy versions, every decision) lives in
`AUDIT_LOG` and is shown on each document's **Journey** in the console.

The engine emits the wire format directly rather than through the DataHub SDK, whose pinned dependencies conflict
with the platform's. Running DataHub itself is a separate stack, about 4 GB of memory on its own:

```powershell
$env:DATAHUB_MAPPED_GMS_PORT = "8088"            # PropDocs' website already uses 8080
datahub docker quickstart                       # or DataHub's docker-compose.quickstart-profile.yml
$env:PDR_DATAHUB_GMS_URL = "http://host.docker.internal:8088"   # its metadata service, as seen from the engine
docker compose up -d engine                     # the next pipeline run publishes; or queue a CATALOG job
```

Checked against a DataHub v1.5 quickstart: all 73 proposals were accepted, and a lineage query from the public
listings returns 12 upstream datasets over four hops, back to each document repository and the object store.

## Configuration

Three layers, each where it belongs:

| Layer | Examples | Changed by | Where |
|---|---|---|---|
| Infrastructure and secrets | database URL, storage endpoint, service URLs, keys | platform team, at deploy | `PDR_*` environment variables (`libs/core/propdocs_core/config.py`); read-only in the console |
| Behaviour | auto-publish and review thresholds, too-close margin, candidates shown, pages read, sync cadence, source and search timeouts, session length | an administrator or the documents team, any time | console → Matching → Settings; range-checked, logged, applied from the next job without a restart (`propdocs_core/runtime.py`, `TUNABLES`) |
| Learned | match weights, the learned matcher's threshold | the training job | `MATCH_MODELS`, promoted only by champion/challenger |

## Security

- **Sources are read-only and isolated.** Only `connectors` holds repository credentials. Both MCP servers
  register every tool as read-only, and contract tests fail otherwise.
- **Egress guard.** A remote MCP URL is resolved and refused if it points at loopback, link-local, private ranges
  or cloud metadata endpoints (`services/connectors/propdocs_connectors/egress.py`).
- **Secrets at rest** are encrypted (`propdocs_core.crypto`) and never returned to the browser.
- **The public origin cannot reach admin routes:** the website's nginx forwards `/api/listings/*` only.
- **Machine access** uses separate credentials: hashed, revocable tokens for the platform MCP, and a service
  token for Airflow on `/internal/*` (off when unset).
- **Sign-in** through Microsoft Entra ID or Google (OIDC), with roles; every configuration change is in
  `PLATFORM_EVENTS`, every document decision in `AUDIT_LOG`.
- **Roles are checked on the server.** Each console router is mounted with an area guard
  (`propdocs_api/identity/roles.py`): GET needs read access to the area, any other method needs change access.
  The console hides what a role cannot open, but hiding is a convenience, not the control.

  | Area | Administrator | Documents team | Website team |
  |---|---|---|---|
  | Documents and review | change | change | change |
  | Properties (add, edit, hide, attach) | change | change | change |
  | Matching | change | change | none |
  | Runs | change | change | read |
  | Connections | change | change | none |
  | Website and enquiries | change | none | change |
  | Activity log, Platform page, sign-in, people, access keys | change | none | none |

  Three roles on purpose: one person who runs it, one team per side (documents in, website out). Accounts with a
  retired role (`REVIEWER`, `VIEWER`) are migrated on start-up by `propdocs_core.db.retire_old_roles`.

- **Demo sign-in** (`PDR_DEMO_LOGIN`) issues a session for a chosen role without a password and also turns on
  "sign-in required". It is on in the local compose file only and must stay off anywhere shared.
- **Website enquiries** are the only public write: validated, length-limited, rate-limited per visitor address (the
  last `X-Forwarded-For` hop, which our nginx sets) and dropped when the hidden honeypot field is filled.

## Scale

| Concern | How it scales today | Next step at much larger volume |
|---|---|---|
| Matching cost | blocking: work grows with evidence per document | partition blocking keys; run comparison in batches per block |
| Re-processing | sha256-incremental: unchanged files are never re-read | Graph delta queries and the Drive changes API instead of full listings |
| Throughput | add engine workers; jobs claimed with `SKIP LOCKED`; inserts batched | one queue message per file (broker or partitioned queue), so many workers share a single large sync |
| Storage | content-addressed object store, deduplicated across sources | lifecycle rules and a cold tier; nothing in the key scheme changes |
| Search | rebuildable projection | index sharding; incremental refresh already exists per property |
| Training | a few seconds on thousands of pairs; pure Python | sample pairs per block, or move fitting to Spark or DuckDB (the model is just m, u and λ) |
| Orchestration | single-node Airflow | Airflow's Helm chart with the Kubernetes executor; the DAGs do not change |

## Observability

- JSON logs from every Python service, one line per event; one line per connector call.
- Engine heartbeats in `ENGINE_HEARTBEATS`, shown on the console's Platform page (Engine workers tab), next to the
  live health of every service the platform runs on.
- Job progress and structured results in `JOBS`; Airflow's run history and task logs on top.
- Decisions in `AUDIT_LOG` with matcher and policy versions; configuration changes in `PLATFORM_EVENTS`.

## Honest limits

- Labels in the demo are synthetic ground truth. Real precision has to be measured on real reviewer decisions,
  which the system is built to collect.
- Scans without a text layer are capped at human review until OCR is added.
- Airflow runs as one container here; its own UI is in demo mode (every visitor is an administrator).
- Schema evolution is additive-only; there is no migration history yet.

## Roadmap

- **OCR** for scanned PDFs at the existing `NO_TEXT_LAYER` plug point.
- **Incremental sync** with Graph delta and Drive changes tokens.
- **pgvector** in the same Postgres for near-duplicate detection and "ask the documents" retrieval.
- **Catalogue, deeper:** the quality checks as DataHub assertions, and Airflow's DataHub plugin for task-level
  lineage.
- **Four-eyes approval** for sensitive document types.
