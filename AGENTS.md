# Working on this repository

Rules for anyone changing PropDocs, person or coding agent. Read `docs/HANDOFF.md` first: what works, what has never been
tried, what is next. `README.md` says what the system does; open the other documents only when the task needs them.

## Ground rules

- **Nothing reaches the public site without a calibrated match or a human approval.** Never add a path around
  `libs/core/propdocs_core/publish.py`; the invariant is monitored as a hard zero (the banner on Home and the
  quality gate both read it). Attaching a document from a property goes through `review.assign()` like any approval.
- **A score never files a document by itself.** Anything the matcher cannot explain goes to a person
  (`matching/router.py`, `needs_person`). Do not trade that for automation: the benchmark gate fails when a document
  with known wording is filed wrongly.
- **Never tune matching to the `BLIND` wording** in `benchmark/documents.py`. When it stops being a surprise, move it
  to `TUNE` and write a new set after freezing the code.
- **Roles are enforced on the server.** Three roles only: administrator, documents team, website team
  (`services/backend/propdocs_api/identity/roles.py`). Mount every console router with an area guard in `main.py`;
  hiding a page in the console is a convenience, not the control. Activity and system health are
  administrator-only.
- **MCP is read-only.** Every tool on both MCP servers is registered with `read_only_hint`; contract tests fail
  otherwise. A tool that changes data needs a design discussion first, not a flag.
- **Secrets never leave the backend or connectors in clear text.** Store them through `propdocs_core.crypto`;
  never return them to the browser, log them, or commit them. `.env`, `var/` and local settings are ignored.
- **Remote MCP URLs go through the egress guard** (`services/connectors/propdocs_connectors/egress.py`).
- **Numbers shown to people are counts, not estimates.** KPIs come from recorded rows (`services/executive.py`);
  the demo corpus is synthetic, so say "calibration, not a result".

- **The website's database role is a control too.** Public routes use `get_public_session`; name the columns you read, never `*`.
- **Requests that create something accept an `Idempotency-Key`**, and the shared client sends one (`postOnce`).

## Code style

- Files stay under **500 lines**. Split by responsibility before a file gets there.
- Constants, settings, table names and status enums are **SCREAMING_SNAKE_CASE** (`SETTINGS`, `DOCUMENTS`,
  `NEEDS_REVIEW`).
- Python 3.11, typed, `ruff` clean. TypeScript strict, React 19, Tailwind v4.
- UI uses the tokens and primitives in `packages/shared`: no raw hex colours or one-off shadows in pages. Third-party
  logos live in `services/admin/public/integrations/` with a line in its `CREDITS.txt`.
- Comments say why, not what. Docstrings on every public function and every MCP tool (clients read them).
- **Keep each file's line endings.** Many files are CRLF; editors, `sed -i` and Python text-mode writes can silently
  turn a file into LF and produce a whole-file diff. Run `python scripts/keep_line_endings.py` before committing.

## Console conventions

- Plain words for leasing and operations staff: "filed automatically", not "auto-accepted at 0.85".
- Lists are paged on the server; the page controls sit **above** the list, beside its filters. Never infinite scroll.
- A page with several views uses tabs (`SegmentedControl`) kept in the address (`?tab=` or `?view=`), not a long scroll.
- Every page has a guide in `services/admin/src/help/knowledge.ts` (purpose, what you can do, roles, tabs, tip). It
  feeds the **?** beside each title and the Help page, and its `roles` decide the menu. Update it in the same commit as the page.
- Overlays opened from the top bar render through a portal (the bar's backdrop blur traps fixed elements).

## Where things go

| Change | Place |
|---|---|
| New document repository | a folder in `services/connectors/propdocs_connectors/providers/` (copy `_template/`) |
| New question for Claude | `services/backend/propdocs_api/platform_mcp/tools/` (copy `templates/mcp/platform_tool.py`) |
| Database change | a numbered step appended to `libs/core/propdocs_core/migrations.py`; nullable columns need none |
| A new way documents mislead the matcher | a family in `services/engine/propdocs_engine/benchmark/documents.py`, first |
| A rule the database enforces (row-level security, append-only) | `libs/core/propdocs_core/security.py`, tested on Postgres in `tests/integration/test_data_tier.py`. A column the website may read is added to its grants there |
| Anything about Kubernetes | `deploy/helm/propdocs`; try it with `deploy/kind/up.sh`. Compose and the chart must keep offering the same settings |
| A new alert | `deploy/helm/propdocs/files/alerts.yaml`, a case in `tests/deploy_alerts.yaml`, a row in `docs/OPERATIONS.md` |
| Another Python package or version | the service's `pyproject.toml`, then `python scripts/lock.py` |
| New infrastructure setting | `libs/core/propdocs_core/config.py`, overridable as `PDR_<NAME>` |
| New setting people may change at run time | `TUNABLES` in `libs/core/propdocs_core/runtime.py` (range, group, plain-words help); it appears in Matching → Settings |
| New address, password or schedule an administrator sets | `GROUPS` in `libs/core/propdocs_core/environment.py`, a check in `services/environment_checks.py`; it appears in Settings → Configuration. Read it from `SETTINGS` when it is used, never at import |
| New console page | `services/admin/src/pages/`, a route in `main.tsx`, a menu entry in `layout/navigation.ts`, a guide in `help/knowledge.ts`, and an area guard on its API |
| New KPI on Home | `services/backend/propdocs_api/services/executive.py` plus a test in `tests/integration/test_overview.py` |
| Shared types or rules between services | `libs/core` |
| Shared UI | `packages/shared/src/ui` |

## Before you commit

```powershell
python -m pytest -q
ruff check .
npm run typecheck
```

All three must pass. For a UI change, look at it: `bash scripts/dev.sh` runs the demo without Docker (console on :5174),
or rebuild the container (`docker compose build admin; docker compose up -d --force-recreate admin`). When a page, role or flow changes, update `README.md`,
`docs/USER_JOURNEY.md`, `docs/HANDOFF.md`, `docs/OPERATIONS.md` when running it changes, and the page guide in the same change, so nothing goes stale.

After a change to matching, also run `python -m propdocs_engine.benchmark.run --write docs` and commit the report with it.
GitHub runs every check on each push to `main`: tests on SQLite and on Postgres, the benchmark gate, the web builds, the chart and
its alerts, security scans, and the whole stack in Docker, destroyed and restored from its backup.

Commits follow Conventional Commits (`feat(connectors): …`, `fix(admin): …`), one concern per commit. The owner works
**straight on `main`**: no branches, no pull requests, author `jinjizz`, no AI co-author or session lines. This is for the
owner's own sessions; anyone else opens a pull request. Dependabot's pull requests are applied as own commits, not merged
([how](docs/OPERATIONS.md#updates-from-dependabot)). After a push, wait for the checks: a red `main` is the next thing
to fix.
