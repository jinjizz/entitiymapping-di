"""Serve a document's PDF bytes: from the object store when it holds them, else from the source.

The object store is the normal path in the Docker stack (MinIO), so the API needs no access to the
repositories. The source fallback keeps tests and minimal local runs working, and covers the window between a
new file being synced and the engine archiving it.
"""

from urllib.parse import quote

from fastapi import HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from propdocs_core.connectors.registry import build_connector
from propdocs_core.models import Document, Source
from propdocs_core.storage import PDF_CONTENT_TYPE, ObjectStoreError, get_object_store


def disposition(name: str | None) -> str:
    """``Content-Disposition`` for a file shown in the browser, whatever its name contains.

    File names come from other people's drives: one with a quote or a line break must not write headers of its own,
    and one in Marathi must arrive as it is (RFC 6266 takes a plain name for old browsers and an encoded one)."""
    if not name:
        return "inline"
    plain = "".join(c if c.isascii() and c.isprintable() and c not in '"\\%' else "_" for c in name)
    return f"inline; filename=\"{plain}\"; filename*=UTF-8''{quote(name, safe='')}"


def file_headers(doc: Document) -> dict[str, str]:
    """The bytes never change (the tag is their checksum); whether the reader may still have them can, so ask."""
    return {"ETag": f'"{doc.sha256}"', "Cache-Control": "private, no-cache"} if doc.sha256 else {}


def pdf_response(session: Session, doc: Document, download_name: str | None = None):
    """A streaming response for the document's bytes, inline in the browser."""
    headers = {**file_headers(doc), "Content-Disposition": disposition(download_name),
               "X-Content-Type-Options": "nosniff"}
    store = get_object_store()
    if store is not None and doc.sha256:
        try:
            if store.exists(doc.sha256):
                return StreamingResponse(store.stream(doc.sha256), media_type=PDF_CONTENT_TYPE,
                                         headers={**headers, "X-Served-From": store.kind})
        except ObjectStoreError:
            pass  # fall through to the source; the store outage shows on the system page
    source = session.scalar(select(Source).where(Source.id == doc.source_id).options(
        load_only(Source.name, Source.kind, Source.root)))
    path = build_connector(source).local_path(doc.rel_path)
    if not path.is_file():
        raise HTTPException(404, "document bytes are not available")
    return FileResponse(path, media_type=PDF_CONTENT_TYPE, headers={**headers, "X-Served-From": "source"})
