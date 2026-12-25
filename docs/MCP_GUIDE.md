# MCP in PropDocs

PropDocs speaks the [Model Context Protocol](https://modelcontextprotocol.io) in both directions, and the same
rule holds for both: **MCP can read and explain; only a person in the console decides.**

| Server | Endpoint | Who calls it | What it offers |
|---|---|---|---|
| **Platform** | `:8000/platform/mcp` | Claude, your agents, scripts | Questions about properties, documents, the review queue and why the engine decided |
| **Connectors** | `:8200/mcp` (internal) | The engine, the backend | Files from every connected repository, behind one set of tools |
| **SharePoint** | `:8301/mcp` (opt-in) | PropDocs, or any MCP client | One SharePoint library, served by its own process in the tenant's network |
| **Google Drive** | `:8302/mcp` (opt-in) | PropDocs, or any MCP client | One Drive folder tree, served by its own process |

The SharePoint and Google Drive providers run **inside** the connectors service by default. Each can also run
as **its own MCP server** (`python -m propdocs_connectors.providers.sharepoint`, or
`docker compose --profile cloud up sharepoint-mcp`), so a client can keep the repository credentials in their own
deployment and connect PropDocs to it as "Any MCP server". Both paths run the same provider code.

```mermaid
flowchart LR
    subgraph clients[Your side]
        claude[Claude / agents]
        yours[Your MCP server<br/>Box, S3, DMS]
    end
    subgraph propdocs[PropDocs]
        platform[Platform MCP<br/>read-only, token-gated]
        api[Backend API + console]
        connectors[Connectors MCP<br/>only holder of repo secrets]
        engine[Engine]
        db[(Postgres<br/>audit log, call log)]
    end
    repos[(SharePoint · Drive<br/>network share)]
    claude -- Bearer token --> platform --> db
    api -- test_source --> connectors
    engine -- list_files / fetch_file --> connectors
    connectors --> repos
    connectors -- MCP client --> yours
    connectors -- every call --> db
```

## Connect Claude in one minute

1. Console → **Settings → AI tools** → create a key (shown once, stored only as a hash).
2. Add the server:

```bash
claude mcp add --transport http propdocs http://localhost:8000/platform/mcp \
  --header "Authorization: Bearer pdr_…"
```

3. Ask: *"Which documents are waiting for review the longest, and why didn't the engine auto-match them?"*

Any MCP client works the same way. From Python:

```python
from mcp.client.client import Client
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client

transport = streamable_http_client("http://localhost:8000/platform/mcp",
                                   http_client=create_mcp_http_client(headers={"Authorization": "Bearer pdr_…"}))
async with Client(transport) as client:
    health = await client.call_tool("platform_health", {})
```

## Where the code is

```text
services/backend/propdocs_api/platform_mcp/
    server.py              MCPServer + registry: every tool in TOOLS, registered read-only
    tools/__init__.py      TOOLS: the list clients see, in order
    tools/health.py        platform_health
    tools/properties.py    search_properties, property_documents
    tools/review.py        review_queue, explain_document
    tools/_shared.py       conventions: row caps, not-found answers, address formatting
    auth.py                Bearer-token gate (hashed, revocable, with an end date)
    app.py                 ASGI wiring mounted by main.py

services/connectors/propdocs_connectors/
    server.py              the tools: list_sources, list_files, fetch_file, test_source, discover_server
    providers/
        base.py            THE CONTRACT: probe / list_files / read_bytes, Check, ProviderSpec
        __init__.py        SPECS -> PROVIDERS: kind -> factory
        standalone.py      runs any provider as its own MCP server (probe, list_files, fetch_file)
        _http.py           OAuth token cache, throttling backoff (429/503 + Retry-After)
        sharepoint/        __init__ (SPEC) · provider.py · settings.py · __main__.py · README.md
        google_drive/      __init__ (SPEC) · provider.py · settings.py · __main__.py · README.md
        mcp_remote/        __init__ (SPEC) · provider.py · mapping.py · discovery.py    any MCP server,
                           speaking the contract or mapped onto it (Recipe 4)
        local_folder/      __init__ (SPEC) · provider.py    a mounted share
        _template/         the same five files, ready to copy
    egress.py              outbound guard: which server URLs the connectors service may call
    wire.py                the contract's JSON shapes, shared by every server
    sources.py             what can be read right now (mounted folders + enabled console connections)
    connection_check.py    the console's "Test" button: config, probe, list, read and verify sha256
    call_log.py            one log line and one CONNECTOR_CALLS row per tool call

templates/mcp/             copy-ready starting points (below)
```

Tools and providers are **plain Python**: a tool is a typed function that returns JSON; a provider is a class
with three methods. Only `server.py` knows about MCP, so everything else is unit-testable without it.

## Recipe 1: a new question for Claude (platform tool)

1. Copy [`templates/mcp/platform_tool.py`](../templates/mcp/platform_tool.py) into `platform_mcp/tools/`.
2. Write the function: typed arguments, a docstring with `Args:` (the model reads it to decide when to call),
   plain JSON back, lists capped with `limited()`.
3. Add it to `TOOLS` in `tools/__init__.py`.

The server registers it read-only and the token gate already covers it. `tests/integration/test_mcp_contracts.py`
fails if it is untyped, undocumented or not in the registry.

## Recipe 2: a new repository (provider folder)

1. Copy [`providers/_template/`](../services/connectors/propdocs_connectors/providers/_template/) to
   `providers/<name>/`; fill in the three `_vendor_*` calls in `provider.py` and the fields in `settings.py`.
2. Add `SourceKind.<KIND>` and a `CATALOG` entry (its console form; mark one field `secret`).
3. Add `<name>.SPEC` to `SPECS` in `providers/__init__.py`.
4. Test it against `httpx.MockTransport`, like `services/connectors/tests/test_providers.py`, including the standalone run.

You get, with no further change: the console form, encryption, the connection test, the call log, engine
ingestion, the review flow, and a standalone MCP server (`python -m propdocs_connectors.providers.<name>`).
`services/connectors/tests/test_contracts.py` fails until the catalog, the registry and the folder layout agree.

## Recipe 3: a new repository with no PropDocs change (your MCP server)

Run [`templates/mcp/source_server`](../templates/mcp/source_server/) next to the repository and swap its two
marked functions for the repository's API. In the console: **Sources → Add a source → Any MCP server**,
then Test, then switch it on. Its credentials never leave your side. The contract test runs this template
against the real provider on every test run, so the starting point always works.

## Recipe 4: an MCP server someone else wrote (Discover + mapping, no code)

Official vendor servers (Box, Dropbox, a DMS) do not speak `list_files` / `fetch_file`. In the console:
**Sources → Add a source → Any MCP server**, give the URL, press **Discover tools**.

1. The backend calls the connectors tool `discover_server`. The URL goes through the **egress guard** first
   (`propdocs_connectors/egress.py`): http(s) only, cloud metadata hosts never, link-local never, private
   addresses only when named in `PDR_EGRESS_PRIVATE_HOSTS`, and `PDR_EGRESS_REQUIRE_HTTPS` for public hosts.
2. The server's tools come back with their read-only hints. A contract server needs nothing more.
3. Otherwise a **suggested mapping** is pre-filled (`providers/mcp_remote/discovery.py`): which tool lists,
   which reads, the argument names, where the files and the base64 content sit (dotted keys) and which fields
   hold path / size / modified / sha256. Missing size or sha256 is computed from the bytes on read.
4. Save, then **Test**: the connection test proves the mapping before the connector is switched on.

The mapping is stored as JSON in the connection's `mapping` setting and read by `ToolMapping.from_config`
(`providers/mcp_remote/mapping.py`). Proven by `services/connectors/tests/test_mcp_mapping.py`, which maps a
foreign server (`search_documents` / `download_document`) end to end.

## Security model

| Rule | Where it is enforced |
|---|---|
| MCP never changes a document | Every tool registered with `read_only_hint`; no write paths in `tools/`; contract tests |
| Platform access needs a live token | `platform_mcp/auth.py`; tokens hashed (`hash_token`), revocable, last use recorded; each ends after 90 days unless you choose otherwise, a year at most |
| The connectors answer only our own services | a service token on every call (`propdocs_core/service_auth.py`), and a network policy on Kubernetes |
| Repository secrets are decrypted in one process | `propdocs_connectors/sources.py` only; Fernet with `PDR_SECRET_KEY` |
| Nothing is read without a trace | `propdocs_connectors/call_log.py`: log line + `CONNECTOR_CALLS` row, shown in the console |
| A connector is live only after it passed a test | `routes/admin_connections.py` refuses to enable an untested connection |
| No calls into the private network or cloud metadata | `propdocs_connectors/egress.py` on every remote MCP URL (discover, test, sync); private hosts only by name in `PDR_EGRESS_PRIVATE_HOSTS` |
| DNS-rebinding protection | Allowed hosts on both servers' transport security settings |
| Paths stay inside their source | Folder provider and the starter server both refuse anything outside their root |
| Least privilege at the vendor | SharePoint: app-only `Sites.Selected` on one site. Drive: service account, `drive.readonly`, Viewer on one folder |

## What is proven, and what is not yet

The SharePoint and Drive providers, and their standalone servers over real HTTP, are tested against recorded
Graph and Drive responses (`httpx.MockTransport`); throttling (429/503 with `Retry-After`) is handled and
tested. Not yet proven against a live tenant: the app registration and admin-consent flow, delta tokens over
time, and streaming of very large files. The first step with a client is a sandbox site with a few test documents
and an admin who can approve the app registration.

## Tests that keep it this way

```bash
python -m pytest services/connectors/tests tests/integration/test_mcp_contracts.py -q
```
