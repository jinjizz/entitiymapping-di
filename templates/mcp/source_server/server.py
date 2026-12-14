"""A complete MCP source server in one file: the PropDocs source contract over a folder.

Copy it, replace the two marked functions with calls to Box, S3, a DMS or anything else, run it next to that
system, and connect it in the PropDocs console as "Any MCP server". PropDocs never needs that system's
credentials: they stay with this process.

Contract (the shapes PropDocs expects):
    list_files(source)            {"source", "files": [{rel_path, folder, file_name, size_bytes, sha256,
                                   modified_at (ISO 8601)}]}
    fetch_file(source, rel_path)  {"source", "rel_path", "size_bytes", "sha256", "content_base64"}

Run:
    pip install mcp==2.3.0 uvicorn
    SOURCE_ROOT=./documents SOURCE_TOKEN=change-me python server.py      # http://127.0.0.1:8300/mcp
"""

import base64
import hashlib
import os
from datetime import UTC, datetime
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

ROOT = Path(os.environ.get("SOURCE_ROOT", "documents")).resolve()
TOKEN = os.environ.get("SOURCE_TOKEN", "")  # empty: no auth (local testing only)
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True)

SERVER = MCPServer(name="example-source", version="1.0.0",
                   instructions="Read-only document source for PropDocs: list_files, then fetch_file.")


# -- replace these two with your repository ------------------------------------------------------------------


def repository_files(source: str) -> list[Path]:
    """Every PDF in the named source. Here: the sub-folder ``source`` of ROOT."""
    base = _inside(ROOT / source)
    return sorted(p for p in base.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf")


def repository_read(source: str, rel_path: str) -> bytes:
    return _inside(ROOT / source / rel_path).read_bytes()


# -- the contract (keep as is) -------------------------------------------------------------------------------


@SERVER.tool(annotations=READ_ONLY)
def list_files(source: str) -> dict:
    """List every PDF in a source, with size, sha256 and modification time."""
    base = ROOT / source
    files = []
    for path in repository_files(source):
        data = path.read_bytes()
        rel_path = path.relative_to(base).as_posix()
        files.append({"rel_path": rel_path, "folder": rel_path.rpartition("/")[0], "file_name": path.name,
                      "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                      "modified_at": datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat()})
    return {"source": source, "files": files}


@SERVER.tool(annotations=READ_ONLY)
def fetch_file(source: str, rel_path: str) -> dict:
    """Return one file's bytes (base64) and their sha256."""
    data = repository_read(source, rel_path)
    return {"source": source, "rel_path": rel_path, "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(), "content_base64": base64.b64encode(data).decode()}


def _inside(path: Path) -> Path:
    resolved = path.resolve()
    if resolved != ROOT and ROOT not in resolved.parents:
        raise ValueError("path is outside the source root")
    return resolved


class RequireToken:
    """Bearer-token check. Put a real identity provider here if the server leaves your network."""

    def __init__(self, app: ASGIApp, token: str) -> None:
        self.app, self.expected = app, f"Bearer {token}".encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self.expected != b"Bearer " and scope["type"] == "http" \
                and dict(scope["headers"]).get(b"authorization") != self.expected:
            await JSONResponse({"error": "unauthorized"}, status_code=401)(scope, receive, send)
            return
        await self.app(scope, receive, send)


def build_app(token: str = TOKEN) -> ASGIApp:
    return RequireToken(SERVER.streamable_http_app(stateless_http=True, json_response=True), token)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(build_app(), host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8300")))
