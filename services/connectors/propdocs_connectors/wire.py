"""The source contract's JSON shapes, shared by the connectors server and every standalone provider server.

    list_files   {"source", "files": [{rel_path, folder, file_name, size_bytes, sha256, modified_at}], "cursor"}
    fetch_file   {"source", "rel_path", "size_bytes", "sha256", "content_base64"}

``providers/mcp_remote`` reads exactly these shapes, so any server that writes them plugs into PropDocs.
"""

import base64
import hashlib
from collections.abc import Iterable
from dataclasses import asdict

from propdocs_core.connectors.base import SourceFile


def file_listing(source: str, files: Iterable[SourceFile]) -> dict:
    records = [{**asdict(item), "modified_at": item.modified_at.isoformat()} for item in files]
    return {"source": source, "files": records, "cursor": max((r["modified_at"] for r in records), default=None)}


def file_payload(source: str, rel_path: str, data: bytes) -> dict:
    return {"source": source, "rel_path": rel_path, "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(), "content_base64": base64.b64encode(data).decode()}
