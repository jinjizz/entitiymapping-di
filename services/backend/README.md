# backend (propdocs_api)

FastAPI service for the public listings API and the admin console API. It reads and writes the database, enqueues
jobs for the engine and calls the search service. It never runs pipeline code.

- `routes/listings.py`: `/api/listings/*`, the only routes the public website can reach
- `routes/admin_documents.py`: documents, review decisions (assign, discard, bulk), document files
- `routes/admin_ops.py`: metrics, evaluation, settings, sources, coverage, audit, jobs, system status
- `routes/admin_connections.py`: connectors: catalog, create, test, switch on, discover an MCP server, call log
- `routes/admin_platform.py`: single sign-on setup, access mode, people, MCP access tokens, change log
- `routes/auth.py` and `identity/`: OIDC sign-in with Entra ID or Google (PKCE, JWKS-verified id_token), sessions
- `routes/site_content.py` and `site/`: the website editor (draft, publish, history, restore)
- `platform_mcp/`: the read-only platform MCP server at `/platform/mcp` (see `docs/MCP_GUIDE.md`)
- `search/`: listing search through the search service, with SQL fallback (`X-Search-Backend` header says which)
- `services/`: queries, review decisions, metrics, evaluation
- `cli/evaluate.py`: offline evaluation against the hidden ground truth

Run locally: `uvicorn propdocs_api.main:APP --port 8000` (from the repo root). Container: `services/backend/Dockerfile`.
