# Handoff

For whoever runs or changes this next. Read this first; the rest of `docs/` is reference.

## What it is, in one paragraph

PropDocs finds which building each document in a company's SharePoint, Google Drive and shared folders belongs to,
files the ones it is sure about, asks a person about the rest, and publishes only approved public types to a website.
It learns from every decision, and it measures its own mistakes.

## Where it stands (December 25, 2026, version 2.0.0)

In one line: **the platform is built and tested; it has not yet met a real document, a real directory or a real cloud.**

### Done

| Area | What there is | Proof |
|---|---|---|
| Matching | Files nothing on an address it cannot explain | [BENCHMARK.md](BENCHMARK.md), the gate on every push |
| Scans | Tesseract, gated on its own confidence | `services/engine/tests/test_ocr.py` |
| Learning and measuring | Weekly, promoted only when better; one filing in twenty checked by a person | `test_learning.py`, `test_spot_checks.py` |
| Runs and Airflow | Same page with Airflow, without it, or while it is down | `test_runs.py`; real Airflow in the Docker check |
| Configuration, your own data | From the console, from a CSV | `test_environment.py`; [YOUR_DATA.md](YOUR_DATA.md) |
| **Sign-in** | Microsoft, Google, any OpenID Connect, SAML; second factor; sessions that end at once; SCIM; keys that expire | `test_sessions.py`, `test_saml.py` |
| **Data protection** | Row-level security for the website, append-only history, services that own nothing, key rotation | `test_data_tier.py` on Postgres |
| **Network** | HTTPS edge, service token, security headers, hardened containers, network policies | [SECURITY.md](SECURITY.md) |
| **Scale** | Shared cache, idempotent requests, one schedule for many workers, search rebuilt without a gap; measured on 200,000 documents | [Numbers](ENTERPRISE_READINESS.md#numbers) |
| **Kubernetes** | Helm chart: autoscaling, disruption budgets, policies, backup job. An upgrade under traffic lost no request | [What was tried](KUBERNETES.md#what-was-tried) |
| **Operations** | Metrics, nine alerts, backup and restore proven by destroying everything, request ids | [OPERATIONS.md](OPERATIONS.md) |
| **Supply chain** | Locked versions, weekly scans, signed releases | `.github/workflows/` |

Bold rows are new in 2.0.0. The full before-and-after: [ENTERPRISE_READINESS.md](ENTERPRISE_READINESS.md).

### Built, but never tried for real

| What | Why not | How to find out |
|---|---|---|
| Real documents | everything so far is synthetic | item 2 below |
| SharePoint, Google Drive | no tenant here; tested on recorded answers | connect one, press **Test** |
| Microsoft, Google, Okta, SCIM | no directory here; tested against one made for the tests | Settings → Sign-in, one afternoon each |
| Storage on AWS S3 | tested on MinIO | Settings → Configuration → Document storage |
| Cloud load balancer, KEDA, vertical autoscaler | not available where this was built | a staging cluster |
| Publishing a release | rehearsed on December 25, 2026: all seven images build for Intel and ARM and pass the scan. Publishing itself needs a version tag, and there is none yet | item 1 below |

### Stopped, on purpose

- **New major versions of Postgres, OpenSearch and Valkey.** Postgres 19 does not open the files of 16: dump, start the new
  version empty, restore. Dependabot is told not to propose them.
- **The database-only website is slow at volume** (about 1 second at 200,000 documents when both search and cache are away). It
  answers, so it was left there. The next step would be a trigram index on the address columns.
- **`EXISTS` and column rights:** the website's database role may read only some columns. A query that selects `*` for it fails
  with *permission denied*; name the columns. `test_public_edge.py` asks every kind of listing question on Postgres.
- **Service names and versions in Compose are written out** (`propdocs-backend:2.0.0`). A release needs them changed in
  `docker-compose.yml` and `Chart.yaml` together; the release workflow refuses when they differ.
- **Pillow has one published weakness without a fix**, in a function PropDocs does not use. The exception is in
  `security.yml`; remove it when there is a version newer than 13.0.0.

## Run it

| I want to | Do this |
|---|---|
| See the demo | `docker compose up -d --build`, then http://localhost:8081 |
| Reset the demo | `docker compose run --rm -e PDR_FORCE_RESEED=1 bootstrap` |
| Go live | [YOUR_DATA.md](YOUR_DATA.md), then [OPERATIONS.md](OPERATIONS.md) for HTTPS and backups |
| Run on Kubernetes | [KUBERNETES.md](KUBERNETES.md); to try it here: `docker compose build && bash deploy/kind/up.sh` |
| Measure it | `python scripts/load/run.py http://localhost:8080` |
| Work faster through a backlog | `docker compose up -d --scale engine=4` |
| See the demo without Docker | `bash scripts/dev.sh`, then http://localhost:5174 (Windows: `scripts\run_demo.ps1 -Local`) |
| Continue in Claude Code | Open this repository in a cloud session. It installs itself and reads `AGENTS.md` |
| Check a change | `python -m pytest -q`, `ruff check .`, `npm run typecheck` |
| Check matching is still safe | `python -m propdocs_engine.benchmark.run --gate` |

## What to watch

Machines watch the rest: [alerts](OPERATIONS.md#alerts).

| Number | Where | Worry when |
|---|---|---|
| Documents public without approval | Home, first line | ever above 0; the pipeline stops by itself |
| Measured accuracy | Matching → How often it is right | below 98% with 20 or more checked |
| Waiting for a person | Home | growing week on week; press *Learn now*, then read the queue for a new kind of document |
| Unreadable files | Matching → Safety checks | above 10%; usually a broken export at the source |
| Sources synced recently | same | a source missed three syncs: test it under Sources |

## When something goes wrong

**A document was filed under the wrong building.** Open it, choose *Another property*. It leaves the website at
once, the correction becomes a training example, and Activity shows which matcher and policy did it. If it
happens twice in the same way, add the pattern to `benchmark/documents.py` first, watch it fail, then fix the rule.

**Too many wrong at once.** Matching → *Go back to fixed rules*. One click; the open queue is re-scored.
Accepted documents are not touched.

**A run failed.** Open Runs. It says what went wrong and what to do. *Run now* is always safe to press again.

**Airflow is down.** Documents can still be filed: *Run now* hands the run to the engine. Airflow
fetches its password and schedules from the console every ten seconds, so the two cannot drift apart. Your own Airflow does
not: set the same password there and under **Settings → Configuration → Runs and Airflow**.

**A run seems stuck.** System health says how many workers are online. A dead worker's job is taken over after 90 seconds
(`PDR_JOB_LEASE_SECONDS`), and given up after three attempts with the reason on the job. Nothing needs clearing by
hand.

**A source is down.** The others carry on, the run says which one was skipped, and nothing of it leaves the website. A share
that had files and suddenly shows none counts as down. If someone really emptied it, switch the source off.

**Everyone is locked out.** `docker compose exec backend python -m propdocs_api.cli.setup_link` prints a one-time
administrator link.

**Restore from backup.** `bash scripts/restore.sh backups/<name> --replace-everything`; on Kubernetes, [these
steps](KUBERNETES.md#restore). `PDR_SECRET_KEY` is not in the backup: without it stored passwords cannot be read.

**Someone lost their phone.** A recovery code signs them in. Without one, an administrator resets their second factor under
**Settings → People**.

**An account looks misused.** Settings → People → sign out everywhere, then deactivate. Both work at once.

**The website is slow.** System health: is search up, is the cache up? Without them every visit asks the database.

**Upgrading a production installation to 2.0.0.** Back up first. The database upgrades itself. Everyone signs in once more, because
sessions moved into the database. `.env` needs a `PDR_SERVICE_TOKEN` if it has none. The backend's own port
is no longer meant for browsers: put HTTPS in front with `docker-compose.tls.yml` or your own proxy, and set
`PDR_TRUSTED_PROXY_HOPS`. Airflow gets a random password if it has none. Values already in `.env` keep working until someone
changes them in the console.

**A configuration change went wrong.** Settings → Configuration → open the part → *Back to the installed values*. If the console
itself cannot be opened, remove the one row and restart the backend:
`docker compose exec postgres psql -U propdocs -c "delete from \"APP_SETTINGS\" where key = 'ENVIRONMENT'"`. The log says who
changed what: Settings → History.

## Change it

| Change | Start in |
|---|---|
| When a person must decide | `services/engine/propdocs_engine/matching/router.py` |
| Words that say whose address it is | `matching/address_roles.py`; wording only one company uses belongs in training data, not here |
| Another OCR reader | `pdf/ocr.py`, one class |
| Another document source | copy `services/connectors/propdocs_connectors/providers/_template` |
| A database change | append a step to `libs/core/propdocs_core/migrations.py`; never edit an old one |
| What a run says on screen | `services/backend/propdocs_api/services/runs.py` |
| A rule the database enforces | `libs/core/propdocs_core/security.py`; its test on Postgres in `test_data_tier.py` |
| A version of something we build on | Dependabot proposes, a person applies it: [how](OPERATIONS.md#updates-from-dependabot) |
| Another way to sign in | `services/backend/propdocs_api/identity/`; anything that speaks OpenID Connect or SAML needs no code |
| How it is deployed | `deploy/helm/propdocs`, then `deploy/kind/up.sh` to try it |
| A matching setting people can edit | `TUNABLES` in `libs/core/propdocs_core/runtime.py` |
| Something an administrator sets up (an address, a password) | `GROUPS` in `libs/core/propdocs_core/environment.py`; its test in `services/backend/propdocs_api/services/environment_checks.py` |

Read [AGENTS.md](../AGENTS.md) before the first commit and [DECISIONS.md](DECISIONS.md) before changing how matching
works.

## Next, in order

**Now**

1. **Read the CodeQL findings** (GitHub → Security → Code scanning): the check is green even when it has some. Then [release
   `v2.0.0`](OPERATIONS.md#release-a-version), which publishes the images the chart points to. Everything else on `main` was green on December 25, 2026, the restore test included.
2. **Run it on 200 real documents** and compare the spot checks with the benchmark. Nothing else tells you as much.
3. **Connect the real directory** and set the second factor to at least *administrators*.

**Before many people depend on it**

4. **Connect a live SharePoint or Drive**, then read only what changed (delta queries).
5. **A staging cluster**: your ingress, your network plugin, KEDA, and a restore done by someone who has not done it before.
6. **An outside penetration test.** [SECURITY.md](SECURITY.md) is what to hand the testers.

**Later, if someone asks**

7. **Four-eyes approval** for leases and title reports.
8. **Several organisations in one installation**, or several regions. Neither is small: [why](DECISIONS.md#12-one-organisation-per-installation).
9. **Near-duplicates and "ask the documents"** with pgvector, in the same Postgres.
