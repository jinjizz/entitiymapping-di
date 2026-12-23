# Handoff

For whoever runs or changes this next. Read this first; the rest of `docs/` is reference.

## What it is, in one paragraph

PropDocs finds which building each document in a company's SharePoint, Google Drive and shared folders belongs to,
files the ones it is sure about, asks a person about the rest, and publishes only approved public types to a website.
It learns from every decision, and it measures its own mistakes.

## State of play

| Area | State | Proof |
|---|---|---|
| Matching | Live. Files nothing on an address it cannot explain | [BENCHMARK.md](BENCHMARK.md), run on every push |
| Scans | Live, Tesseract, gated on its own confidence | `services/engine/tests/test_ocr.py` |
| Learning | Live. Weekly, promoted only when better | `tests/integration/test_learning.py` |
| Measuring real accuracy | Live. Needs people to do the spot checks | `tests/integration/test_spot_checks.py` |
| Scaling out | Live. Large runs are shared; a killed worker is replaced | `tests/integration/test_queue.py`, on Postgres |
| Runs and Airflow | Live. Same page with Airflow, without it, or while it is down | `tests/integration/test_runs.py`; real Airflow in the Docker check |
| Configuration | Live. Airflow, schedules, storage, search, DataHub and scan languages from the console; copying to a new store not yet tried on a live S3 account | `tests/integration/test_environment.py`; the Airflow password in the Docker check |
| Your own data | Live. CSV in, no code changes | [YOUR_DATA.md](YOUR_DATA.md) |
| Production mode | Live. Refuses demo secrets, console closed by default | `tests/integration/test_production_mode.py` |
| SharePoint and Google Drive | Built, tested on recorded responses, **not yet on a live tenant** | `services/connectors/tests/` |
| Real documents | **Never run on any.** Everything so far is synthetic | the first job for whoever picks this up |

## Run it

| I want to | Do this |
|---|---|
| See the demo | `docker compose up -d --build`, then http://localhost:8081 |
| Reset the demo | `docker compose run --rm -e PDR_FORCE_RESEED=1 bootstrap` |
| Go live | [YOUR_DATA.md](YOUR_DATA.md) |
| Work faster through a backlog | `docker compose up -d --scale engine=4` |
| See the demo without Docker | `bash scripts/dev.sh`, then http://localhost:5174 (Windows: `scripts\run_demo.ps1 -Local`) |
| Continue in Claude Code | Open this repository in a cloud session. It installs itself and reads `AGENTS.md` |
| Check a change | `python -m pytest -q`, `ruff check .`, `npm run typecheck` |
| Check matching is still safe | `python -m propdocs_engine.benchmark.run --gate` |

## What to watch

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

**Restore from backup.** Postgres is the system of record: back it up. MinIO can be refilled from the sources, search
from Postgres. Keep `PDR_SECRET_KEY` with the backup, or stored credentials cannot be read.

**Upgrading a production installation from before December 23, 2026.** Nothing to prepare: the database
upgrades itself, and Airflow gets a random password if it has none. Values already in `.env` keep working until someone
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
| A matching setting people can edit | `TUNABLES` in `libs/core/propdocs_core/runtime.py` |
| Something an administrator sets up (an address, a password) | `GROUPS` in `libs/core/propdocs_core/environment.py`; its test in `services/backend/propdocs_api/services/environment_checks.py` |

Read [AGENTS.md](../AGENTS.md) before the first commit and [DECISIONS.md](DECISIONS.md) before changing how matching
works.

## Next, in order

1. **Run it on 200 real documents** and compare the spot checks with the benchmark. Nothing else tells you as much.
2. **Connect a live SharePoint or Drive**, then read only what changed (delta queries).
3. **Backups and alerts** for your hosting: Postgres dumps, and an alert on the first two rows of *What to watch*.
4. **Four-eyes approval** for leases and title reports, if your auditors ask.
