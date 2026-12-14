"""Serve a document's PDF bytes: from the object store when it holds them, else from the source.

The object store is the normal path in the Docker stack (MinIO), so the API needs no access to the
repositories. The source fallback keeps tests and minimal local runs working, and covers the window between a
new file being synced and the engine archiving it.
"""

from fastapi import HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from propdocs_core.connectors.registry import build_connector
from propdocs_core.models import Document, Source
from propdocs_core.storage import PDF_CONTENT_TYPE, ObjectStoreError, get_object_store


def pdf_response(session: Session, doc: Document, download_name: str | None = None):
    """A streaming response for the document's bytes, inline in the browser."""
    disposition = f'inline; filename="{download_name}"' if download_name else "inline"
    store = get_object_store()
    if store is not None and doc.sha256:
        try:
            if store.exists(doc.sha256):
                return StreamingResponse(store.stream(doc.sha256), media_type=PDF_CONTENT_TYPE,
                                         headers={"Content-Disposition": disposition, "X-Served-From": store.kind,
                                                  "Cache-Control": "private, max-age=3600"})
        except ObjectStoreError:
            pass  # fall through to the source; the store outage shows on the system page
    path = build_connector(session.get(Source, doc.source_id)).local_path(doc.rel_path)
    if not path.is_file():
        raise HTTPException(404, "document bytes are not available")
    return FileResponse(path, media_type=PDF_CONTENT_TYPE, filename=download_name,
                        content_disposition_type="inline", headers={"X-Served-From": "source"})
