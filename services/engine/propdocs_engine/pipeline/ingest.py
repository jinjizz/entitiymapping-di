"""Stage 1 (CONNECT): sync sources into DOCUMENTS and run the PDF engine. Idempotent and batched."""

import logging
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.constants import ENGINE_ACTOR, AuditAction, DocStatus, MatchMethod
from propdocs_core.models import AppSetting, AuditLog, Connection, Document, Source
from propdocs_core.publish import refresh_publication
from propdocs_core.storage import ObjectStoreError, get_object_store, store_identity
from propdocs_engine.connectors import ConnectorError, build_connector
from propdocs_engine.pdf import classify_doc_type, extract_pdf
from propdocs_engine.pdf.extractor import ERROR_NO_TEXT_LAYER

LOG = logging.getLogger(__name__)
ERROR_SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
BATCH_SIZE = 200
ARCHIVED_TO = "ARCHIVED_TO"  # APP_SETTINGS row: the store the filed documents were last copied to
SUDDENLY_EMPTY = 10  # a source that had this many files and now lists none is treated as down, not as emptied
Progress = Callable[[int, int], None]


def _audit(session: Session, doc: Document, action: AuditAction, to_status: DocStatus, note: str) -> None:
    session.add(AuditLog(document_id=doc.id, action=action, actor=ENGINE_ACTOR, method=MatchMethod.AUTO,
                         from_status=doc.status, to_status=to_status, note=note))


def _chunks(ids: Sequence[int]) -> Iterator[Sequence[int]]:
    """Slices small enough for one statement: Postgres accepts at most 65,535 parameters."""
    for start in range(0, len(ids), BATCH_SIZE):
        yield ids[start:start + BATCH_SIZE]


@dataclass
class Synced:
    """What a look at every source found. ``failed`` maps a source that could not be read to the reason."""

    seen: int = 0
    failed: dict[str, str] = field(default_factory=dict)


class SourceLooksDownError(RuntimeError):
    """The source answered, but with nothing where there was plenty."""


class NoSourceReachableError(RuntimeError):
    """Not one source could be read."""


def sync_sources(session: Session) -> Synced:
    """Look for new, changed and removed files in every source.

    A source that is down does not hold up the others: its changes are rolled back, it is reported, and it is
    read again on the next run. Only when none can be read does the run fail."""
    found = Synced()
    managed = dict(session.execute(select(Connection.source_id, Connection.enabled)).all())
    sources = [s for s in session.scalars(select(Source)).all()
               # not one switched off in the console, or only reachable through the connectors service
               if s.id not in managed or (managed[s.id] and SETTINGS.CONNECTORS_MCP_URL)]
    for source in sources:
        try:
            with session.begin_nested():
                found.seen += _sync_source(session, source)
        except Exception as exc:  # noqa: BLE001  (every connector fails in its own way)
            LOG.warning("source %s could not be read: %s", source.name, exc, exc_info=True)
            found.failed[source.name] = str(exc)[:200]
    session.commit()
    if found.failed and len(found.failed) == len(sources):
        name, reason = next(iter(found.failed.items()))
        raise NoSourceReachableError(f"No source could be read. {name}: {reason}")
    refresh_publication(session)
    return found


def _sync_source(session: Session, source: Source) -> int:
    """Insert new files, re-process changed ones (sha256 differs) and revoke documents whose source file
    disappeared, so the listings site never serves a stale document. Returns files seen.

    Only the few columns needed for the comparison are held in memory, so a library of millions of files does
    not have to fit there with its text."""
    seen = 0
    connector = build_connector(source)
    known = {path: (doc_id, sha, status) for doc_id, path, sha, status in session.execute(
        select(Document.id, Document.rel_path, Document.sha256, Document.status)
        .where(Document.source_id == source.id))}
    present: set[str] = set()
    for item in connector.list_files():
        seen += 1
        present.add(item.rel_path)
        before = known.get(item.rel_path)
        if before is None:
            session.add(Document(source_id=source.id, rel_path=item.rel_path, folder=item.folder,
                                 file_name=item.file_name, sha256=item.sha256, size_bytes=item.size_bytes))
        elif before[1] != item.sha256 or before[2] == DocStatus.SOURCE_REMOVED:
            doc = session.get(Document, before[0])
            _audit(session, doc, AuditAction.SOURCE_CHANGED, DocStatus.NEW, "new version in source")
            doc.sha256, doc.size_bytes, doc.status = item.sha256, item.size_bytes, DocStatus.NEW
        if seen % BATCH_SIZE == 0:
            session.flush()
            session.expunge_all()
    had = sum(status != DocStatus.SOURCE_REMOVED for _, _, status in known.values())
    if not seen and had >= SUDDENLY_EMPTY:
        # An unmounted share looks exactly like an empty folder. Taking it at its word would pull every one of
        # its documents off the website.
        raise SourceLooksDownError(f"it listed no files, and had {had} before")
    gone = [doc_id for path, (doc_id, _, status) in known.items()
            if path not in present and status != DocStatus.SOURCE_REMOVED]
    for ids in _chunks(gone):
        for doc in session.scalars(select(Document).where(Document.id.in_(ids))):
            _audit(session, doc, AuditAction.SOURCE_REMOVED, DocStatus.SOURCE_REMOVED, "deleted or moved in source")
            doc.status = DocStatus.SOURCE_REMOVED
        session.flush()
    session.execute(update(Source).where(Source.id == source.id).values(last_synced_at=datetime.now(UTC)))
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
    an outage). Idempotent, and it asks a source only for what the store does not have: after a restore the sources may
    not be there yet. Returns objects written."""
    store = get_object_store()
    if store is None:
        return 0
    sources = {s.id: build_connector(s) for s in session.scalars(select(Source))}
    written = 0
    rows = session.scalars(select(Document).where(Document.status.not_in((DocStatus.NEW, DocStatus.SOURCE_REMOVED))))
    for doc in rows:
        try:
            if not store.exists(doc.sha256):
                written += store.put_file(doc.sha256, sources[doc.source_id].local_path(doc.rel_path))
        except (ConnectorError, ObjectStoreError, OSError) as exc:
            LOG.warning("backfill skipped document %s: %s", doc.id, exc)
    LOG.info("object store backfill wrote %s objects", written)
    return written


def follow_store(session: Session) -> int:
    """When the object store was changed in the console, copy what is already filed into the new one.

    Returns objects written. An interrupted copy starts again on the next run and skips what is there."""
    row, now = session.get(AppSetting, ARCHIVED_TO), store_identity()
    before = row.value.get("store") if row else None
    if before == now:
        return 0
    written = archive_backfill(session) if before is not None else 0
    if row is None:
        session.add(AppSetting(key=ARCHIVED_TO, value={"store": now}, updated_by=ENGINE_ACTOR))
    else:
        row.value = {"store": now}
    session.commit()
    return written


def _copy_reading(session: Session, doc: Document) -> bool:
    """Reuse the text of a byte-identical document already read, so a copied scan is not put through OCR twice."""
    twin = session.scalar(select(Document).where(
        Document.sha256 == doc.sha256, Document.id != doc.id, Document.text_excerpt != "",
        Document.status.not_in((DocStatus.NEW, DocStatus.ERROR))).limit(1))
    if twin is None:
        return False
    doc.page_count, doc.text_excerpt, doc.ocr_confidence = twin.page_count, twin.text_excerpt, twin.ocr_confidence
    doc.doc_type = classify_doc_type(doc.file_name, twin.text_excerpt)
    doc.status, doc.error_code = DocStatus.EXTRACTED, None
    return True


def _extract(session: Session, doc: Document, path: Path) -> bool:
    """Read one file into its row. Returns False when the file itself is unreadable."""
    if _copy_reading(session, doc):
        return True
    result = extract_pdf(path)
    doc.page_count = result.page_count
    doc.ocr_confidence = result.ocr_confidence
    doc.text_excerpt = result.text[: SETTINGS.TEXT_EXCERPT_CHARS]
    doc.doc_type = classify_doc_type(doc.file_name, result.text)
    if result.ok or result.error_code == ERROR_NO_TEXT_LAYER:
        # Scans still carry filename/folder evidence; the resolver caps them at human review.
        doc.status, doc.error_code = DocStatus.EXTRACTED, result.error_code
        return True
    doc.status, doc.error_code = DocStatus.ERROR, result.error_code
    session.add(AuditLog(document_id=doc.id, action=AuditAction.EXTRACT_ERROR, actor=ENGINE_ACTOR,
                         method=MatchMethod.AUTO, to_status=DocStatus.ERROR, note=result.error_code))
    return False


def extract_batch(session: Session, ids: Sequence[int], _job_id: int | None = None,
                  _options: dict | None = None) -> dict[str, int]:
    """Fetch, archive and read these NEW documents. Returns counts; the caller commits.

    A file that cannot be fetched right now (source down, throttled, just moved) stays NEW for the next run and
    does not stop the others."""
    sources = {s.id: build_connector(s) for s in session.scalars(select(Source))}
    store = get_object_store()
    counts = {"processed": 0, "errors": 0, "unavailable": 0}
    for chunk in _chunks(ids):
        for doc in session.scalars(select(Document).where(Document.id.in_(chunk), Document.status == DocStatus.NEW)):
            try:
                path = sources[doc.source_id].local_path(doc.rel_path)
            except Exception as exc:  # noqa: BLE001  (every connector fails in its own way)
                LOG.warning("document %s is not available, will retry next run: %s", doc.id, exc)
                doc.error_code = ERROR_SOURCE_UNAVAILABLE
                counts["unavailable"] += 1
                continue
            if store is not None:
                _archive(store, doc, path)
            counts["errors"] += not _extract(session, doc, path)
            counts["processed"] += 1
        session.flush()
    return counts


def new_document_ids(session: Session) -> Sequence[int]:
    """Documents waiting to be read, oldest first."""
    return session.scalars(select(Document.id).where(Document.status == DocStatus.NEW).order_by(Document.id)).all()


def extract_new(session: Session, progress: Progress | None = None) -> tuple[int, int]:
    """Read every NEW document in this process. Returns (processed, errors)."""
    ids = new_document_ids(session)
    counts = extract_batch(session, ids)
    session.commit()
    if progress:
        progress(len(ids), len(ids))
    LOG.info("extracted %s documents (%s errors)", counts["processed"], counts["errors"])
    return counts["processed"], counts["errors"]
