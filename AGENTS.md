# Working on this repository

Rules for anyone changing PropDocs, person or coding agent. Read `README.md` first for what the system does.

## Ground rules

- **Nothing reaches the public site without a calibrated match or a human approval.** Never add a path around
  `libs/core/propdocs_core/publish.py`; the invariant is monitored as a hard zero.
- **MCP is read-only.** Every tool on both MCP servers is registered with `read_only_hint`; contract tests fail
  otherwise. A tool that changes data needs a design discussion first, not a flag.
- **Secrets never leave the backend or connectors in clear text.** Store them through `propdocs_core.crypto`;
  never return them to the browser, log them, or commit them. `.env`, `var/` and local settings are ignored.
- **Remote MCP URLs go through the egress guard** (`services/connectors/propdocs_connectors/egress.py`).

## Code style

- Files stay under **500 lines**. Split by responsibility before a file gets there.
- Constants, settings, table names and status enums are **SCREAMING_SNAKE_CASE** (`SETTINGS`, `DOCUMENTS`,
  `NEEDS_REVIEW`).
- Python 3.11, typed, `ruff` clean. TypeScript strict, React 19, Tailwind v4.
- UI uses the tokens and primitives in `packages/shared`: no raw hex colours or one-off shadows in pages.
- Comments say why, not what. Docstrings on every public function and every MCP tool (clients read them).

## Where things go

| Change | Place |
|---|---|
| New document repository | a folder in `services/connectors/propdocs_connectors/providers/` (copy `_template/`) |
| New question for Claude | `services/backend/propdocs_api/platform_mcp/tools/` (copy `templates/mcp/platform_tool.py`) |
| New setting | `libs/core/propdocs_core/config.py`, overridable as `PDR_<NAME>` |
| Shared types or rules between services | `libs/core` |
| Shared UI | `packages/shared/src/ui` |

## Before you commit

```powershell
python -m pytest -q
ruff check .
npm run typecheck
```

All three must pass. Commits follow Conventional Commits (`feat(connectors): …`, `fix(admin): …`), one concern
per commit. Do not push without the owner's go-ahead.
