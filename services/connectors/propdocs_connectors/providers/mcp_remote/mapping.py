"""How a third-party MCP server's tools map onto the source contract.

Servers that already speak the contract (``list_files`` / ``fetch_file`` in the shapes of ``wire.py``) need no
mapping. For any other server (an official Box, Dropbox or DMS MCP server, say) the administrator picks, in the
console, which tool lists files and which one reads a file, and where the fields are in their results:

    {
      "list_tool": "search_files",   "list_args": {"folder": "{source}"},   "files_key": "entries",
      "fetch_tool": "download_file", "fetch_args": {"file_id": "{path}"},   "content_key": "data.base64",
      "fields": {"rel_path": "path_display", "size_bytes": "size", "modified_at": "server_modified",
                 "sha256": ""}
    }

``{source}`` and ``{path}`` are filled in per call; keys may be dotted (``data.base64``). An empty ``sha256``
field means the server publishes none, so files are hashed on read, like SharePoint.
"""

import json
from dataclasses import dataclass, field
from typing import Any

from propdocs_connectors.errors import SourceError

CONTRACT_FIELDS = {"rel_path": "rel_path", "size_bytes": "size_bytes", "modified_at": "modified_at",
                   "sha256": "sha256"}


@dataclass(frozen=True)
class ToolMapping:
    list_tool: str = "list_files"
    list_args: dict[str, str] = field(default_factory=lambda: {"source": "{source}"})
    files_key: str = "files"
    fetch_tool: str = "fetch_file"
    fetch_args: dict[str, str] = field(default_factory=lambda: {"source": "{source}", "rel_path": "{path}"})
    content_key: str = "content_base64"
    fields: dict[str, str] = field(default_factory=lambda: dict(CONTRACT_FIELDS))

    @classmethod
    def from_config(cls, raw: str | None) -> "ToolMapping":
        """The contract when ``raw`` is empty; otherwise the administrator's mapping, validated."""
        if not raw or not raw.strip():
            return cls()
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise SourceError("tool mapping is not valid JSON") from exc
        mapping = cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
        if not mapping.list_tool or not mapping.fetch_tool:
            raise SourceError("tool mapping needs a list tool and a fetch tool")
        if not mapping.fields.get("rel_path"):
            raise SourceError("tool mapping needs the field that holds each file's path")
        return mapping

    @property
    def is_contract(self) -> bool:
        return self == ToolMapping()

    @property
    def tools(self) -> set[str]:
        return {self.list_tool, self.fetch_tool}

    def list_arguments(self, source: str) -> dict[str, str]:
        return _fill(self.list_args, source=source, path="")

    def fetch_arguments(self, source: str, path: str) -> dict[str, str]:
        return _fill(self.fetch_args, source=source, path=path)

    def files(self, result: Any) -> list[dict]:
        items = pick(result, self.files_key) if self.files_key else result
        if not isinstance(items, list):
            raise SourceError(f"{self.list_tool} did not return a list at {self.files_key or 'the top level'!r}")
        return items

    def field_of(self, item: dict, name: str) -> Any:
        key = self.fields.get(name, "")
        return pick(item, key) if key else None


def pick(data: Any, dotted: str) -> Any:
    """``pick({"a": {"b": 1}}, "a.b") == 1``; None when any step is missing."""
    for step in dotted.split("."):
        if not isinstance(data, dict):
            return None
        data = data.get(step)
    return data


def _fill(template: dict[str, str], *, source: str, path: str) -> dict[str, str]:
    return {k: v.replace("{source}", source).replace("{path}", path) for k, v in template.items()}
