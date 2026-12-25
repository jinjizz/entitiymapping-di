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
    ENG[engine workers<br/>read + OCR · match · route]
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
  API -. password and schedules .-> AF
  API -. configuration, encrypted .-> PG
  PG -. read again between jobs .-> ENG
  ENG -- claim job --> PG
  ENG -- write once --> S3
  ENG -- results --> PG
  API --> PG
  API -- stream PDF --> S3
  API --> SRCH --> OS
  ADM --> API
  WEB -- /api/listings only --> API
  API -. may disappear .- CACHE[(Valkey<br/>answers, request limits)]
```

Between people and this picture sits an HTTPS edge: Caddy with Docker, your ingress on Kubernetes
([OPERATIONS.md](OPERATIONS.md), [KUBERNETES.md](KUBERNETES.md)).

| Service | Runs as | Owns |
|---|---|---|
| `connectors` | MCP server | All access to document repositories. Lists and fetches files; logs every call. Nothing else holds source credentials. |
| `engine` | 1..N workers | The pipeline: sync, archive, extract, match, route, train, check. Claims jobs from the queue. |
| `airflow` | Airflow 3 (standalone), under `supervise.py` | When and in what order stages run, retries, run history, the failing quality gate. |
| `backend` | FastAPI, stateless | Read models, review decisions, settings, the configuration (tests and saves it), the internal API for Airflow. Never runs pipeline code. |
| `postgres` | Postgres 16 | Every record and every decision; the job queue; Airflow's metadata (separate database). |
| `minio` | MinIO (S3 API) | Original document bytes, stored once per content hash. |
| `search` + `opensearch` | FastAPI + OpenSearch | A typo-tolerant listing index, rebuilt from Postgres at any time. |
| `cache` | Valkey, optional | Answers of the public website, request limits, and sign-in steps under way, shared by every backend. Nothing that cannot be worked out again. |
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
  E->>E: extract text (OCR for scanned pages), classify type
  E->>Q: job SUCCEEDED
  AF->>API: poll job, then queue RESOLVE
  E->>E: cut into parts, shared with idle workers
  E->>E: whose address? → block → compare → score → route
  E->>Q: candidates, assignment, audit row (model + policy version)
  AF->>API: queue QUALITY
  E->>Q: checks, a blocking failure fails the job and the Airflow run
```

1. **Sync.** Each source is listed. A file is new, changed (different sha256), unchanged (skipped) or gone (its
   document is revoked from the public site at once).
2. **Archive.** The bytes go to MinIO under their sha256. The same file in two sources is stored once. The key
   never changes for the same bytes, so a stored object can never be stale.
3. **Extract.** Text and page count, with two PDF backends in fallback order, and a document type from the name
   and the text. Pages without a text layer go through OCR (Tesseract), and the reader's average confidence is kept
   with the document. A byte-identical copy reuses the text already read. Unreadable files are kept and marked, not
   dropped; a file the source cannot deliver right now stays *new* for the next run.
4. **Match.** See [Entity resolution](#entity-resolution).
5. **Route.** Confident, clearly ahead of the runner-up **and explained**: filed automatically. Plausible, too close to
   call, or with something unexplained in the text: a person decides. Implausible: set aside, kept for audit. Two
   accepted documents of an exclusive type (two current leases) on one property: a conflict, unless the newer one
   declares itself a successor with a later date.
6. **Review.** A reviewer approves, corrects, discards, or files a document under several properties. Each correction
   becomes an alias scoped to the document type, so the next similar file matches on its own, and a training label. One
   automatic filing in twenty is also picked at random for someone to confirm.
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

- `propdocs_pipeline`, every 15 minutes: `sync_and_read_documents` → `match_to_properties` → `quality_gate` →
  `publish_metadata`.
- `propdocs_learning`, weekly: `train_and_evaluate` → `quality_gate`.

Each task queues one engine job and waits for it. Airflow never imports PropDocs code, so the engine can change
freely behind the job contract (a kind in; a status, a message and a structured result out). The CLI and the console use the same queue and do the same four steps.

**One run, whoever starts it.** A row in `RUNS` groups the jobs of one trip through the pipeline. Airflow passes its run id
with every job (one job per step); the engine's own timer does all four steps in one job and records each as it goes.
`services/backend/propdocs_api/services/runs.py` turns either into the same steps, sentences and advice for the Runs
page. The history is read from our own tables, so it needs no answer from Airflow.

| What happens | What the system does |
|---|---|
| Airflow loses track of a step and retries it | the retry joins the job still running; the work is not started twice |
| Airflow is down or paused and someone presses *Run now* | the whole run goes straight to the engine |
| Airflow fails before it reaches the backend (a wrong token) | the Runs page says so and names the setting |
| One source cannot be read | its changes are rolled back, the others carry on, the run says which was skipped |
| A source that had files suddenly lists none | treated as down, not as emptied: nothing is taken off the website |

**Airflow is set up from the console.** `services/orchestrator/supervise.py` runs Airflow and asks the backend every ten
seconds (`/internal/airflow`, with the service token) for the password and the schedules. A new password works at the next
sign-in, a new schedule at the next look at the DAGs. Airflow is started again only when it goes from open to needing a
password, and it never starts without an answer: open to everyone must not be the fallback.

With Airflow chosen the engine stops scheduling itself. Without it (the default outside Docker), the worker
queues a sync as often as the console says, so small deployments need nothing else.

### Sharing work, and losing a worker

```mermaid
sequenceDiagram
  participant A as Worker A (owns the job)
  participant Q as Postgres (JOBS, JOB_PARTS)
  participant B as Worker B (idle)
  A->>Q: claim the job: lease 90 s, attempt 1
  A->>Q: write parts of 250 documents
  par
    A->>Q: claim part 1, do it, close it with its results
  and
    B->>Q: claim part 2, do it, close it with its results
  end
  Note over A: killed
  Note over Q: the lease runs out
  B->>Q: claim the job: attempt 2, plan only what is left
  B->>Q: finish: conflicts, publication, done
```

- **Leases** are renewed from a background thread, so a long job is not mistaken for a dead worker
  (`propdocs_engine/queue.py`).
- **A part and its results share one transaction**, and closing it checks the attempt number. A worker that stalls past
  its lease and wakes up later finds its part closed or taken over, and its work is rolled back.
- **Three attempts**, then the job fails with the reason. A document that breaks a part cannot block the queue forever.
- **One bad file does not stop a run.** Errors are recorded per document.

`tests/integration/test_queue.py` starts three real workers on Postgres, kills the owner of a run with no warning, and
checks that every document was decided exactly once.

**Why a Postgres queue and not a message broker:** jobs are few and long, they need durable state the console can show,
and results commit together with the queue row. See [DECISIONS.md](DECISIONS.md#5-postgres-is-the-queue).

## Storage

| Store | Holds | Rebuildable from |
|---|---|---|
| Postgres | properties, documents, candidates, assignments, aliases, audit log, jobs, model registry, settings, connections, users, sessions, idempotency keys | [backups](OPERATIONS.md#back-up-and-restore) (it is the system of record) |
| MinIO | original document bytes, `documents/<2>/<2>/<sha256>.pdf` | the sources (re-sync and archive) |
| OpenSearch | the listing search index | Postgres (`rebuild` on the search service) |
| Valkey (optional) | answers for the website, request limits, sign-ins under way | nothing to rebuild: it may be emptied at any time |

The API streams a PDF from MinIO when it holds the bytes and falls back to the source otherwise (between a sync
and the archive step, or with storage switched off). Responses say which with `X-Served-From`. Every write checks
the digest, so a truncated download can never be stored under the wrong key. `PDR_OBJECT_STORE` selects `s3`
(MinIO, AWS S3, R2, any S3 API), `local` (a directory with the same layout) or `none`.

New tables and nullable columns are added on start-up. Anything else (a wider column, a relaxed constraint) is a numbered
step in `libs/core/propdocs_core/migrations.py`: each runs once, in order, is recorded in `SCHEMA_MIGRATIONS`, and
services starting at the same moment take turns. On Kubernetes one job does it before the new version starts, with the login that
owns the tables (`propdocs_engine/cli/migrate.py`); the services themselves cannot change the schema.

## Entity resolution

```mermaid
flowchart TB
  D[Document<br/>name · folder · whole text] --> R{Whose address?<br/>address_roles.py}
  R -->|Premises:, located at ...| S[subject]
  R -->|Landlord:, notices to ...| O[somebody else's:<br/>never evidence]
  R -->|no label| L[learned model<br/>role_model.py]
  L -->|sure| S
  L -->|sure| O
  L -->|unfamiliar wording| U[unexplained]
  S & U --> B[Blocking<br/>code · alias · number + street · postcode]
  B --> C[Compare and score<br/>rules or Fellegi-Sunter]
  C --> T{Router<br/>router.py}
  T -->|high score, explained| A[Filed automatically]
  T -->|anything unexplained| P[A person]
  T -->|no match| X[Set aside]
  A -.->|1 in 20 at random| P
  P -.->|approve · correct · discard| M[(training labels)]
  M -.-> C & L
```

### 1. Reading: whose address is it

A lease names the building and, often first, the landlord's office. To a fuzzy matcher both are perfect matches. Before
anything is scored, the text is split into three parts (`matching/address_roles.py`):

- **subject:** introduced by "Premises:", "property located at", "Re:" and similar, on that line only;
- **somebody else's:** tied to a party or purpose by a label, a possessive or an explicit phrase ("Landlord:", "the
  Tenant's mailing address", "notices to", "comparable"). A party merely mentioned nearby explains nothing;
- **the rest.**

Somebody else's text is never evidence. An address in the rest is **unlabelled**, and a small model may settle it:

**The learned reading** (`matching/role_model.py`) is a logistic regression over the nine words on each side of an
address, with digits masked and the address itself left out, so it learns how documents talk and not which buildings are
popular. Its examples come from reviewers: in a document they filed, the chosen property's address is a subject and
every other address of ours is not. Three limits keep it honest:

1. it makes no claim below 90% probability, and none its calibration set does not support (95% precision proven, with
   95% confidence);
2. it says nothing when it knows less than 60% of the closest words;
3. a label in the document always overrules it.

### 2. Blocking and comparison

Comparing every document with every property costs documents × properties. Instead a document is compared only with
properties it shares evidence with (`matching/blocking.py`). The rules are a union, so one missing signal does not lose
the match, and each is a dictionary lookup:

| Rule | How it stays independent of the list's size |
|---|---|
| a code or parcel number, exact or one edit away | the roughly 110 codes one edit from the token are looked up directly |
| a learned alias | lookup |
| a house number followed by a word of its street | lookup on the pair |
| a postcode | lookup; above 200 properties it is narrowed by street word and house number |

A document with no evidence at all is compared with everything only when the list is under 5,000 properties.

The formats of codes, parcel numbers and postcodes are learned from the master list, so nothing here is specific to a
country or a numbering scheme.

For each candidate pair the engine records features, then a **comparison vector**, one level per signal:

| Signal | Levels (strongest first) |
|---|---|
| Property code | exact in file name or folder · exact in text · parcel number · one edit away · none |
| Street address | similarity ≥ 0.95 · ≥ 0.75 · ≥ 0.50 · ≥ 0.25 · lower |
| Postcode | same · different · *absent* |
| Learned alias | reviewer-confirmed alias · none |

Address similarity is a fuzzy partial alignment (RapidFuzz) of the normalised address inside the normalised text.
Normalisation folds case and accents, maps street suffixes and directionals to short forms, and drops noise words such as
"final" or "scan". The house number must stand beside the matched street, or the score is cut: a street name alone is
weak evidence, and in a long document the number can turn up anywhere. Long documents are reduced to their opening and
the words after every house number the list knows, so the premises on page nine still count.

### 3. Scoring: two matchers, one live

**Rule matcher** (`rules-v2`, `matching/scorer.py`): hand-set weights (an exact code is worth more than an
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
   ground truth in the demo. Discarded documents count too: they teach what is not ours. With fewer labels, expectation-maximisation over the blocked pairs is the fallback.
   Labels win because EM can latch onto the blocking key: pairs are blocked on postcode, so nearly every candidate
   "agrees" on it, and EM may learn "same postcode" as the definition of a match. We saw exactly that on the demo
   corpus.
3. The address-role model learns on two thirds of the labelled documents and sets its limits on the other third.
4. A threshold is **calibrated**: the lowest score at which precision on the calibration split is at least 99%.
   It is chosen over the observed scores, because probabilities crowd just below 1.0 where a fixed 0.01 grid
   cannot separate them.

### 4. Routing: a high score is not enough

`route()` applies the thresholds; `needs_person()` lists evidence that looks strong and is known to mislead. Both
matchers go through it. A document goes to a person, whatever its score, when it

- also mentions another of our properties and nothing explains why, unless a code and a labelled address agree;
- names several properties as its subject, or a different one from the top candidate;
- has only an unlabelled address, or only a folder name, pointing at the property;
- was read from a scan with less than 80% word confidence.

The best address of a named subject always outranks an address or code mentioned in passing. The reason is stored on the
decision and shown to the reviewer in words.

### 5. Champion and challenger, and what a number proves

A fixed ~20% of documents (by a hash of their path) is held out. It is never used for fitting or for choosing a
threshold. A newly trained model (the challenger) is scored on it at its own calibrated threshold, the live matcher (the
champion) at the threshold it really runs with, and both through the live routing rules. The challenger goes live only if
it files more held-out documents without falling below the champion's precision or 99%. Either way, both results are
stored in `MATCH_MODELS`, so a decision not to promote is visible too.

Every precision comes with the lowest value it proves (`precision_lower_bound`, a one-sided 95% Clopper-Pearson bound).
61 right out of 61 is 100% and proves 95%.

Exactly one matcher is live. Every engine decision in `AUDIT_LOG` records the matcher version (`rules-v2` or
`fs-<hash>`) and the routing-policy version. An audit can therefore say which model, with which weights and thresholds,
made a decision, months later and after retraining. Rolling back to the rules is one click in the console, and it
re-scores only the open queue; accepted decisions are never silently changed.

**How well it works** is measured in three places, each harder to fool than the last:

| | What it answers |
|---|---|
| Held-out split of the demo corpus | does the loop work? |
| [Benchmark](BENCHMARK.md) with blind wording, run on every push | does it stay safe on documents nobody tuned for? |
| Spot checks on your documents (`propdocs_core/spot_checks.py`) | how often is it wrong here, this month? |

Spot checks are chosen by a hash of the document, so a re-run picks the same ones and nobody can steer them. Reviewers'
corrections cannot replace them: people only see what the matcher was unsure of.

### 6. What vectors are, and are not, used for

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
`services/admin/src/help/knowledge.ts`, which feeds both the **?** beside each title and the Help page.

| Page | Who | What it is for |
|---|---|---|
| Home | everyone | What needs this person, most urgent first; the last run; four numbers and a trend. Every figure is a count (`services/executive.py`) |
| Review, Documents | admin, documents team | Decide uncertain matches; every document with its journey |
| Properties | everyone | Filter by state, city and document type present or missing; add, edit or hide buildings; read, attach and see suggested documents |
| Runs, Sources, Matching | admin, documents team | Each run step by step, with what went wrong and what to do; sources and their read log; how often matching is right, and its settings |
| Website editor, Enquiries | admin, website team | Edit the public site like a document and publish; answer enquiries |
| Activity, System health, Settings | admin | Every decision; whether each service works; sign-in, people and access keys |

Conventions: lists are paged on the server with the controls above the list, pages with several views use tabs
kept in the address (`?tab=`), and the menu folds to icons (Ctrl+B) or, on a phone, into a drawer. Screens show words, never codes: status names
live in `packages/shared/src/ui/Badge.tsx`, run sentences in `services/runs.py`.

## Data quality

`QUALITY` runs after every pipeline run (`pipeline/quality.py`) and reports in sentences:

| Check | Severity | Passes when |
|---|---|---|
| Only approved documents are public | blocking | no public document lacks a calibrated match or a human approval |
| Only people attach a document to several properties | blocking | no automatic filing shares a document with another property |
| Automatic filing is accurate | warning | at least 98% of spot checks were right (once 20 are done) |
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

Four layers, each where it belongs:

| Layer | Examples | Changed by | Where |
|---|---|---|---|
| Needed to start | database URL, encryption key, service token, production mode | platform team, at deploy | `.env`; listed with the reason in the console |
| Connections and schedules | Airflow and its password, run times, storage, search, DataHub, scan languages, addresses, the second step at sign-in, demo sign-in | an administrator, any time | console → Settings → Configuration (`propdocs_core/environment.py`, `GROUPS`); a `PDR_*` variable is the value until then |
| Behaviour | auto-publish and review thresholds, too-close margin, candidates shown, pages read, source and search timeouts, session length | an administrator or the documents team, any time | console → Matching → Settings; range-checked, logged, applied from the next job without a restart (`propdocs_core/runtime.py`, `TUNABLES`) |
| Learned | match weights, the learned matcher's threshold | the training job | `MATCH_MODELS`, promoted only by champion/challenger |

```mermaid
sequenceDiagram
  participant A as Administrator
  participant API as backend
  participant T as Airflow, S3, DataHub ...
  participant PG as Postgres (APP_SETTINGS)
  participant E as engine
  participant S as supervise.py
  participant AF as Airflow
  A->>API: only the values that differ
  API->>API: check the values, a new address needs its secret again
  API->>T: try them (environment_checks.py)
  alt the test fails
    API-->>A: what to correct, nothing is saved unless the administrator insists
  else it works
    API->>PG: save, secrets encrypted, with who and when
  end
  E->>PG: read again between two jobs
  Note over E: after a change of storage the next run<br/>copies the files before it relies on them
  S->>API: every 10 s, with the service token
  S->>AF: write the password and schedules, restart only if it must
```

The website asks the backend which console may show it in a frame, so the editor's preview follows the console's address.

## Security

The full picture, with what to hand a tester, is in [SECURITY.md](SECURITY.md).

- **The database is a second barrier:** requests of the public website run as a Postgres role that row-level security limits to
  what is published; the history can only be added to; services can run with a login that owns nothing
  (`propdocs_core/security.py`).
- **Services prove who they are** to each other with a shared token (`propdocs_core/service_auth.py`).
- **Production mode** (`PDR_ENVIRONMENT=production`) refuses to start with demo secrets, demo sign-in or insecure cookies
  (`propdocs_core/preflight.py`), and the console needs a session whatever its switches say. The first administrator
  gets in through a one-time link made on the server (`propdocs_api/identity/setup_link.py`).
- **Sources are read-only and isolated.** Only `connectors` holds repository credentials. Both MCP servers
  register every tool as read-only, and contract tests fail otherwise.
- **Egress guard.** A remote MCP URL is resolved and refused if it points at loopback, link-local, private ranges
  or cloud metadata endpoints (`services/connectors/propdocs_connectors/egress.py`).
- **Secrets at rest** are encrypted (`propdocs_core.crypto`) and never returned to the browser. A new address needs the secret
  again (`SECRET_FOR`): otherwise anyone with the console could have a stored password sent to a server of their own.
- **Nobody can lock everyone out:** demo sign-in goes off only when company sign-in is on and a real administrator exists.
- **The public origin cannot reach admin routes:** the website's nginx forwards `/api/listings/*` only.
- **Machine access** uses separate credentials: hashed tokens with one purpose and an end date for the platform MCP and
  the company directory (SCIM), and a service token for Airflow on `/internal/*` (off when unset).
- **Sign-in** through Microsoft, Google, any OpenID Connect directory or SAML, with a second factor and sessions that can
  be ended at once; every configuration change is in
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
  | Activity, System health, sign-in, people, access keys | change | none | none |

  Three roles on purpose: one person who runs it, one team per side (documents in, website out). Accounts with a
  retired role (`REVIEWER`, `VIEWER`) are migrated on start-up by `propdocs_core.db.retire_old_roles`.

- **Demo sign-in** (`PDR_DEMO_LOGIN`) issues a session for a chosen role without a password and also turns on
  "sign-in required". It is on in the local compose file only and must stay off anywhere shared.
- **Website enquiries** are the only public write: validated, length-limited, rate-limited per visitor address
  (counted back over our own proxies only, `PDR_TRUSTED_PROXY_HOPS`) and dropped when the hidden honeypot field is filled.

## Scale

Measured on 200,000 documents: [the numbers](ENTERPRISE_READINESS.md#numbers).

| Concern | How it scales today | Next step at much larger volume |
|---|---|---|
| Matching cost | indexed blocking: a few milliseconds per document at 100,000 properties, one core | load only the blocks a part needs instead of the whole list per worker |
| Re-processing | sha256-incremental: unchanged files are never re-read | Graph delta queries and the Drive changes API instead of full listings |
| Throughput | runs are cut into parts that every worker shares; a lost worker is replaced | parallel listing per source; OCR on its own worker pool |
| Storage | content-addressed object store, deduplicated across sources | lifecycle rules and a cold tier; nothing in the key scheme changes |
| Website traffic | stateless backends behind a load balancer, a shared cache with ETags; the figures behind a page are counted for that page only | a read replica for the public role |
| Doing things twice | idempotency keys in Postgres for everything that creates something | |
| Schedules | one lock in Postgres decides which worker starts a run | |
| Search | rebuildable projection, built beside the live one | index sharding; incremental refresh already exists per property |
| Training | about 8 seconds on a thousand labelled documents; pure Python | sample pairs per block, or move fitting to Spark or DuckDB (the model is just m, u and λ) |
| Orchestration | single-node Airflow | Airflow's Helm chart with the Kubernetes executor; the DAGs do not change |

## Observability

- JSON logs from every Python service, one line per event; one line per connector call. A `request_id` follows a request from
  nginx through every service.
- `/metrics` for Prometheus on every service, and [nine alerts](OPERATIONS.md#alerts).
- Engine heartbeats in `ENGINE_HEARTBEATS`, shown on the console's System health page, next to the
  live health of every service the platform runs on.
- Job progress and structured results in `JOBS`; Airflow's run history and task logs on top.
- Decisions in `AUDIT_LOG` with matcher and policy versions; configuration changes in `PLATFORM_EVENTS`.

## Honest limits

- Labels in the demo are synthetic ground truth. Real precision has to be measured on real reviewer decisions,
  which the system is built to collect.
- Handwriting, stamps over text and complex tables are beyond Tesseract. Such scans go to a person.
- SharePoint and Google Drive have been tested on recorded responses, not on a live tenant.
- Airflow runs as one container here, with one shared password in production. Use its SSO auth manager and Helm chart for
  a larger team.
- One organisation per installation, one region.
- Accepted documents are not reopened when better evidence arrives; only the open queue is re-scored.

## Roadmap

- **A run on real documents**, before anything else.
- **Incremental sync** with Graph delta and Drive changes tokens.
- **pgvector** in the same Postgres for near-duplicate detection and "ask the documents" retrieval.
- **Catalogue, deeper:** the quality checks as DataHub assertions, and Airflow's DataHub plugin for task-level
  lineage.
- **Four-eyes approval** for sensitive document types.
