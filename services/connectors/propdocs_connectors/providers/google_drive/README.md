# Google Drive provider

Reads one Drive or shared-drive folder tree with a service account, read-only.

| | |
|---|---|
| Auth | Service account key, signed JWT (RS256) exchanged for an access token |
| Scope | `https://www.googleapis.com/auth/drive.readonly` |
| Access | Share the folder with the service account's email as **Viewer**. No domain-wide delegation needed |
| Listing | Recursive walk, PDFs only, shared drives included, following `nextPageToken` |
| sha256 | Drive's `sha256Checksum`; a file without one is hashed once on read |
| Next step at scale | `changes.list` with a stored start page token instead of full walks |

## Use it inside PropDocs

Console → Connections → Add connector → Google Drive → paste the key JSON and folder ID → Test → Switch on.

## Run it as its own MCP server

```bash
export GDRIVE_FOLDER_ID=1AbCdEf… GDRIVE_SERVICE_ACCOUNT_FILE=/secrets/propdocs-sa.json
export GDRIVE_SOURCE_NAME="Marketing Drive" GDRIVE_MCP_TOKEN=change-me GDRIVE_MCP_PORT=8302
python -m propdocs_connectors.providers.google_drive      # http://127.0.0.1:8302/mcp
```

Or `docker compose --profile cloud up gdrive-mcp`. Then connect PropDocs to it as **Any MCP server**.

Tools: `probe()`, `list_files(source)`, `fetch_file(source, rel_path)`. All are read-only.
