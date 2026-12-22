"""Read-side queries for the admin console and listings site (paginated, filterable)."""

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from propdocs_api.schemas.common import PageParams
from propdocs_api.schemas.dto import DocumentRow
from propdocs_core import spot_checks
from propdocs_core.models import Document, MatchCandidate, Property, Source


def paginate(session: Session, stmt: Select, params: PageParams) -> tuple[list, int]:
    total = session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = session.execute(stmt.limit(params.page_size).offset(params.offset)).all()
    return rows, total


def document_rows_stmt(
    status: list[str] | None, doc_type: list[str] | None, source_id: int | None,
    q: str | None, min_score: float | None, max_score: float | None,
    spot_check: bool = False,
) -> Select:
    top = select(MatchCandidate).where(MatchCandidate.rank == 1).subquery()
    stmt = (
        select(Document, Source.name, Property.property_code, top.c.reason)
        .join(Source, Source.id == Document.source_id)
        .outerjoin(top, top.c.document_id == Document.id)
        .outerjoin(Property, Property.id == top.c.property_id)
    )
    if spot_check:
        stmt = stmt.where(Document.id.in_(spot_checks.waiting_ids()))
    if status:
        stmt = stmt.where(Document.status.in_(status))
    if doc_type:
        stmt = stmt.where(Document.doc_type.in_(doc_type))
    if source_id:
        stmt = stmt.where(Document.source_id == source_id)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Document.file_name.ilike(like), Document.folder.ilike(like),
                              Property.property_code.ilike(like)))
    if min_score is not None:
        stmt = stmt.where(Document.top_score >= min_score)
    if max_score is not None:
        stmt = stmt.where(Document.top_score <= max_score)
    return stmt.order_by(Document.top_score.desc().nulls_last(), Document.id)


def to_row(doc: Document, source_name: str, code: str | None, reason: str | None) -> DocumentRow:
    return DocumentRow(
        id=doc.id, source_name=source_name, folder=doc.folder, file_name=doc.file_name, doc_type=doc.doc_type,
        status=doc.status, error_code=doc.error_code, top_score=doc.top_score, top_property_code=code,
        top_reason=reason, updated_at=doc.updated_at,
    )
