# search (propdocs_search)

Owns the OpenSearch listing index; no other service talks to OpenSearch. The index is a projection of Postgres and
can be rebuilt at any time.

| Endpoint | Purpose |
|---|---|
| `GET /health` | Service and cluster health, index size |
| `POST /v1/listings/search` | `ListingQuery` → ranked property ids, total |
| `POST /v1/index/rebuild` | Full rebuild (the engine calls it after every job) |
| `POST /v1/index/properties` | Refresh the given properties (the backend calls it after review decisions) |

Run locally: `uvicorn propdocs_search.main:APP --port 8100` with `PDR_OPENSEARCH_URL` set, and point the backend at
it with `PDR_SEARCH_SERVICE_URL`.
