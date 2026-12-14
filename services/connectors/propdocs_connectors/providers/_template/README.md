# Provider template

Copy this folder to `providers/<name>/` to connect a new repository (Box, S3, Dropbox, iManage, NetDocuments…).
It has the same shape as `sharepoint/` and `google_drive/`, so read one of those next to it.

| File | You change |
|---|---|
| `provider.py` | the three `_vendor_*` calls, and `kind` |
| `settings.py` | the env prefix and the fields the vendor needs |
| `__init__.py` | the `SPEC`: kind, title, factory, standalone settings |
| `__main__.py` | the import path |
| `README.md` | what the vendor must grant: scopes, sharing, network |

Then, outside the folder:

1. `SourceKind.<KIND>` in `libs/core/propdocs_core/constants.py`.
2. The console form in `libs/core/propdocs_core/connectors/catalog.py`. Mark one field `secret`.
3. Add `<name>.SPEC` to `SPECS` in `providers/__init__.py`.
4. A test with `httpx.MockTransport`, like `services/connectors/tests/test_providers.py`.

`services/connectors/tests/test_contracts.py` fails until the catalog, the registry and the folder layout agree. Once it passes, the
console form, encryption, connection test, call log, engine ingestion, review flow and standalone MCP server
(`python -m propdocs_connectors.providers.<name>`) all work with no further change.
