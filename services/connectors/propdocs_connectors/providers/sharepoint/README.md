# SharePoint provider

Reads one SharePoint Online document library (or one folder in it) through Microsoft Graph, read-only.

| | |
|---|---|
| Auth | Entra app registration, client credentials (app-only) |
| Permission | Graph application permission `Sites.Selected`, granted on this one site (or `Sites.Read.All`) |
| Listing | Recursive walk of the library, PDFs only, following `@odata.nextLink` |
| sha256 | Graph publishes none: each file is hashed once per version (eTag) and remembered |
| Next step at scale | Graph `delta` queries with a stored `deltaLink` instead of full walks |

## Use it inside PropDocs

Console → Connections → Add connector → SharePoint Online → paste the values below → Test → Switch on.

## Run it as its own MCP server

Deploy it where the tenant wants it, so the client secret never leaves that deployment. Then connect PropDocs
to it as **Any MCP server**.

```bash
export SHAREPOINT_TENANT_ID=… SHAREPOINT_CLIENT_ID=… SHAREPOINT_CLIENT_SECRET=…
export SHAREPOINT_SITE_URL=https://contoso.sharepoint.com/sites/Leasing SHAREPOINT_LIBRARY=Documents
export SHAREPOINT_SOURCE_NAME="Leasing SharePoint" SHAREPOINT_MCP_TOKEN=change-me SHAREPOINT_MCP_PORT=8301
python -m propdocs_connectors.providers.sharepoint      # http://127.0.0.1:8301/mcp
```

Or `docker compose --profile cloud up sharepoint-mcp`.

Tools: `probe()`, `list_files(source)`, `fetch_file(source, rel_path)`. All are read-only.

## Granting Sites.Selected

1. App registration → API permissions → Microsoft Graph → Application → `Sites.Selected` → admin consent.
2. Grant the app read access on the one site (Graph `POST /sites/{site-id}/permissions` with role `read`, or
   `Grant-PnPAzureADAppSitePermission -Permissions Read`).
