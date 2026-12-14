# Starter MCP source server

One file, about 100 lines, that serves documents to PropDocs over MCP. Copy it, swap the two marked functions for
your repository's API, and run it next to that repository. PropDocs connects to it like any other source, and the
repository's credentials stay on your side.

```bash
pip install mcp==2.3.0 uvicorn
SOURCE_ROOT=./documents SOURCE_TOKEN=change-me python server.py     # serves http://127.0.0.1:8300/mcp
```

Then in the PropDocs console: **Connectors → Add connector → Any MCP server**

| Field | Value |
|---|---|
| Server URL | `http://<host>:8300/mcp` |
| Source name on that server | a folder under `SOURCE_ROOT` (or whatever your `repository_files` understands) |
| Bearer token | the `SOURCE_TOKEN` you set |

Press **Test**. The test calls `list_files` and `fetch_file` and checks the sha256 of three files. Once it
passes, switch the connector on.

`services/connectors/tests/test_contracts.py` runs this exact file against the PropDocs provider on every test run,
so the template can't drift from the contract.
