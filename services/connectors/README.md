# connectors (propdocs_connectors)

Document repositories exposed as read-only **MCP tools** (streamable HTTP, `:8200/mcp`). The engine reads every
source through them and the backend tests console connections through them, so neither holds a repository
secret: only this service decrypts one.

| Tool | Returns |
|---|---|
| `list_sources()` | Repositories this server can reach, with their kind |
| `list_files(source)` | File metadata (path, folder, size, sha256, modified) and a sync cursor |
| `fetch_file(source, rel_path)` | Base64 bytes plus sha256; the engine verifies it and caches by hash |
| `test_source(source)` | The console's connection check: config, reach, list, read and verify three files |
| `discover_server(url, token)` | Another MCP server's tools, whether it speaks the contract, and a suggested tool mapping |

Callers need the service token (`PDR_SERVICE_TOKEN`), and on Kubernetes a network policy lets only the engine, its bootstrap job and the backend in.
`/health`, `/health/live` and `/metrics` are beside `/mcp`.

Every call writes one JSON log line and one `CONNECTOR_CALLS` row (the console's *Sources → Read log*).

Providers live one per folder in `propdocs_connectors/providers/` (SharePoint, Google Drive, any MCP server,
network share, and `_template/`). SharePoint and Google Drive also run as their own MCP servers:
`python -m propdocs_connectors.providers.sharepoint` / `.google_drive`, or `docker compose --profile cloud up`.

Layout, the provider contract and how to add a repository: [`docs/MCP_GUIDE.md`](../../docs/MCP_GUIDE.md).

Every remote MCP URL passes the outbound guard (`egress.py`) first: http(s) only, never cloud metadata or
link-local addresses, private hosts only when listed in `PDR_EGRESS_PRIVATE_HOSTS` (default: `connectors`,
`localhost`, `127.0.0.1`, `host.docker.internal`); set `PDR_EGRESS_REQUIRE_HTTPS=true` to refuse plain http to
public hosts.

Run locally: `python -m propdocs_connectors` with `PDR_CONNECTOR_ROOT` set to the shared-drives folder.
