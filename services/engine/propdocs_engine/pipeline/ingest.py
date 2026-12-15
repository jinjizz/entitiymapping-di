"""Stage 1 (CONNECT): sync sources into DOCUMENTS and run the PDF engine. Idempotent and batched."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.constants import ENGINE_ACTOR, AuditAction, DocStatus, MatchMethod
from propdocs_core.models import AuditLog, Connection, Document, Source
from propdocs_core.publish import refresh_publication
from propdocs_core.storage import ObjectStoreError, get_object_store
from propdocs_engine.connectors import build_connector
from propdocs_engine.pdf import classify_doc_type, extract_pdf
from propdocs_engine.pdf.extractor import ERROR_NO_TEXT_LAYER

LOG = logging.getLogger(__name__)
BATCH_SIZE = 200
Progress = Callable[[int, int], None]


def _audit(session: Session, doc: Document, action: AuditAction, to_status: DocStatus, note: str) -> None:
    session.add(AuditLog(document_id=doc.id, action=action, actor=ENGINE_ACTOR, method=MatchMethod.AUTO,
                         from_status=doc.status, to_status=to_status, note=note))


def sync_sources(session: Session) -> int:
    """Discover files; insert new ones, re-process changed ones (sha256 differs) and revoke documents
    whose source file disappeared, so the listings site never serves a stale document. Returns files seen."""
    seen = 0
    managed = dict(session.execute(select(Connection.source_id, Connection.enabled)).all())
    for source in session.scalars(select(Source)).all():
        if source.id in managed and (not managed[source.id] or not SETTINGS.CONNECTORS_MCP_URL):
            continue  # switched off in the console, or only reachable through the connectors service
        connector = build_connector(source)
        existing = {d.rel_path: d for d in session.scalars(select(Document).where(Document.source_id == source.id))}
        present: set[str] = set()
        for item in connector.list_files():
            seen += 1
            present.add(item.rel_path)
            doc = existing.get(item.rel_path)
            if doc is None:
                session.add(Document(source_id=source.id, rel_path=item.rel_path, folder=item.folder,
                                     file_name=item.file_name, sha256=item.sha256, size_bytes=item.size_bytes))
            elif doc.sha256 != item.sha256 or doc.status == DocStatus.SOURCE_REMOVED:
                _audit(session, doc, AuditAction.SOURCE_CHANGED, DocStatus.NEW, "new version in source")
                doc.sha256, doc.size_bytes, doc.status = item.sha256, item.size_bytes, DocStatus.NEW
            if seen % BATCH_SIZE == 0:
                session.flush()
        for rel_path, doc in existing.items():
            if rel_path not in present and doc.status != DocStatus.SOURCE_REMOVED:
                _audit(session, doc, AuditAction.SOURCE_REMOVED, DocStatus.SOURCE_REMOVED, "deleted or moved in source")
                doc.status = DocStatus.SOURCE_REMOVED
        source.last_synced_at = datetime.now(UTC)
    session.commit()
    refresh_publication(session)
    return seen


def _archive(store, doc: Document, path) -> None:
    """Copy the bytes into the object store under their sha256. A store outage must not stop extraction:
    readers fall back to the source, and the next run archives what was missed."""
    try:
        store.put_file(doc.sha256, path)
    except (ObjectStoreError, OSError) as exc:
        LOG.warning("object store write failed for document %s: %s", doc.id, exc)


def archive_backfill(session: Session) -> int:
    """Copy already-processed documents into the object store (first start with storage switched on, or after
    an outage). Idempotent: stored objects are skipped without re-sending bytes. Returns objects written."""
    store = get_object_store()
    if store is None:
        return 0
    sources = {s.id: build_connector(s) for s in session.scalars(select(Source))}
    written = 0
    rows = session.scalars(select(Document).where(Document.status.not_in((DocStatus.NEW, DocStatus.SOURCE_REMOVED))))
    for doc in rows:
        try:
            written += store.put_file(doc.sha256, sources[doc.source_id].local_path(doc.rel_path))
        except (ObjectStoreError, OSError) as exc:
            LOG.warning("backfill skipped document %s: %s", doc.id, exc)
    LOG.info("object store backfill wrote %s objects", written)
    return written


def extract_new(session: Session, progress: Progress | None = None) -> tuple[int, int]:
    """Run the PDF engine on NEW documents. Returns (processed, errors)."""
    sources = {s.id: build_connector(s) for s in session.scalars(select(Source))}
    ids = session.scalars(select(Document.id).where(Document.status == DocStatus.NEW)).all()
    processed = errors = 0
    store = get_object_store()
    for start in range(0, len(ids), BATCH_SIZE):
        batch = session.scalars(select(Document).where(Document.id.in_(ids[start : start + BATCH_SIZE]))).all()
        for doc in batch:
            path = sources[doc.source_id].local_path(doc.rel_path)
            if store is not None:
                _archive(store, doc, path)
            result = extract_pdf(path)
            doc.page_count = result.page_count
            doc.text_excerpt = result.text[: SETTINGS.TEXT_EXCERPT_CHARS]
            doc.doc_type = classify_doc_type(doc.file_name, result.text)
            if result.ok or result.error_code == ERROR_NO_TEXT_LAYER:
                # Scans still carry filename/folder evidence; the resolver caps them at human review.
                doc.status, doc.error_code = DocStatus.EXTRACTED, result.error_code
            else:
                errors += 1
                doc.status, doc.error_code = DocStatus.ERROR, result.error_code
                session.add(AuditLog(document_id=doc.id, action=AuditAction.EXTRACT_ERROR, actor=ENGINE_ACTOR,
                                     method=MatchMethod.AUTO, to_status=DocStatus.ERROR, note=result.error_code))
            processed += 1
        session.commit()
        if progress:
            progress(processed, len(ids))
    LOG.info("extracted %s documents (%s errors)", processed, errors)
    return processed, errors
