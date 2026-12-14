"""Discover what an MCP server offers, and suggest how its tools map onto the source contract.

The console calls this when an administrator pastes a server URL: it shows the server's tools and pre-fills the
mapping. The suggestion is a starting point; the connection test is what proves it.
"""

import re

from propdocs_connectors.providers.mcp_remote.mapping import ToolMapping
from propdocs_connectors.providers.mcp_remote.provider import RemoteMcpProvider

LIST_HINTS = ("list_files", "list", "search", "files", "browse", "children", "query")
FETCH_HINTS = ("fetch_file", "download", "fetch", "read", "get_file", "content", "get")
PATH_ARGS = ("rel_path", "path", "file_path", "file_id", "id", "key", "uri", "name")
SOURCE_ARGS = ("source", "folder", "folder_id", "drive", "library", "bucket", "container", "root", "path")


def discover(url: str, token: str) -> dict:
    provider = RemoteMcpProvider({"url": url, "remote_source": ""}, token)
    tools = [{"name": t.name, "description": (t.description or "").strip()[:300],
              "arguments": sorted((t.input_schema or {}).get("properties", {})),
              "read_only": bool(t.annotations and t.annotations.read_only_hint)}
             for t in provider.list_tools()]
    names = {t["name"] for t in tools}
    speaks_contract = ToolMapping().tools <= names
    return {"tools": tools, "speaks_contract": speaks_contract,
            "suggested_mapping": None if speaks_contract else _suggest(tools)}


def _suggest(tools: list[dict]) -> dict:
    list_tool = _best(tools, LIST_HINTS)
    fetch_tool = _best([t for t in tools if t["name"] != (list_tool or {}).get("name")], FETCH_HINTS)
    list_arg = _first_arg(list_tool, SOURCE_ARGS)
    fetch_path_arg = _first_arg(fetch_tool, PATH_ARGS)
    return {
        "list_tool": (list_tool or {}).get("name", ""),
        "list_args": {list_arg: "{source}"} if list_arg else {},
        "files_key": "files",
        "fetch_tool": (fetch_tool or {}).get("name", ""),
        "fetch_args": {fetch_path_arg: "{path}"} if fetch_path_arg else {},
        "content_key": "content_base64",
        "fields": {"rel_path": "path", "size_bytes": "size", "modified_at": "modified", "sha256": ""},
    }


def _best(tools: list[dict], hints: tuple[str, ...]) -> dict | None:
    def score(tool: dict) -> int:
        name = tool["name"].lower()
        return max((len(hints) - i for i, h in enumerate(hints) if re.search(rf"(^|_){h}", name)), default=0)

    ranked = sorted((t for t in tools if score(t)), key=score, reverse=True)
    return ranked[0] if ranked else None


def _first_arg(tool: dict | None, preferred: tuple[str, ...]) -> str:
    args = (tool or {}).get("arguments", [])
    return next((a for a in preferred if a in args), args[0] if args else "")
