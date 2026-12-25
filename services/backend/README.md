# backend (propdocs_api)

FastAPI service for the public listings API and the admin console API. It reads and writes the database, enqueues
jobs for the engine and calls the search service. It never runs pipeline code.

- `routes/listings.py`: `/api/listings/*`, the only routes the public website can reach
- `routes/admin_documents.py`: documents, review decisions (assign, discard, bulk, several properties), spot checks, files
- `routes/admin_ops.py`: metrics, the Overview KPIs (`/overview`), evaluation, sources, coverage, jobs; the activity log
  (`/audit`) and platform status (`/system`) are administrator-only
- `routes/admin_properties.py`: add, edit and hide properties; a property's documents and suggested documents
- `routes/admin_matching.py`: the live matcher, retraining, data quality and the runtime settings (`TUNABLES`)
- `routes/admin_environment.py`, `services/environment_checks.py`: Settings → Configuration, each part tested before it is saved
- `routes/admin_runs.py`: the Runs page: schedule, history, run now, pause, with Airflow or without (`services/runs.py`,
  `services/airflow.py`)
- `routes/admin_connections.py`: connections: catalog, create, test, switch on, discover an MCP server, read log
- `routes/admin_platform.py`: company sign-in and the history of changes
- `routes/admin_people.py`: people, their open sessions, access keys for AI tools and for the directory
- `routes/enquiries.py`: website enquiries (public submit, staff workflow)
- `routes/internal.py`: the service-token API: Airflow queues engine jobs and fetches its password and schedules
- `routes/auth.py`, `routes/auth_directory.py` and `identity/`: sign-in with OpenID Connect or SAML, the second factor, sessions in the database
- `routes/scim.py`: the company directory adds and deactivates people
- `routes/health.py`: alive, ready, and `/metrics` for Prometheus
- `routes/site_content.py` and `site/`: the website editor (draft, publish, history, restore)
- `platform_mcp/`: the read-only platform MCP server at `/platform/mcp` (see `docs/MCP_GUIDE.md`)
- `search/`: listing search through the search service, with SQL fallback (`X-Search-Backend` header says which)
- `services/`: queries, review decisions, metrics, the Overview KPIs (`executive.py`), evaluation
- `identity/setup_link.py`, `cli/setup_link.py`: the one-time administrator link for a new installation
- `identity/roles.py`: the three roles and the area guard every console router is mounted with
- `cli/rotate_secrets.py`: stores every secret again under a new `PDR_SECRET_KEY`
- `cli/evaluate.py`: offline evaluation against the hidden ground truth

Run locally: `uvicorn propdocs_api.main:APP --port 8000` (from the repo root). Container: `services/backend/Dockerfile`.
