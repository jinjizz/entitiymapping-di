"""TEMPLATE: a new tool on the platform MCP server (``/platform/mcp``).

Copy into ``services/backend/propdocs_api/platform_mcp/tools/<area>.py``, rename, then add the function to
``TOOLS`` in ``tools/__init__.py``. That is the whole change: the server registers it read-only, the token gate
already protects it, and ``tests/integration/test_mcp_contracts.py`` checks it.

Rules (the contract test enforces the first three):
    1. Read-only. Never write, approve, publish or delete. Decisions belong to a person in the console.
    2. Typed arguments and a docstring with an Args section: the model reads both to decide when to call it.
    3. Return plain JSON. Use ids the console uses, so a person can open the same row.
    4. Cap lists with ``limited()``; answer a missing row with ``not_found()`` instead of raising.
    5. One session per call (``with SESSION_FACTORY() as session``), closed before returning.
"""

from sqlalchemy import func, select

from propdocs_api.platform_mcp.tools._shared import limited
from propdocs_core.db import SESSION_FACTORY
from propdocs_core.models import Document


def documents_by_type(doc_type: str, limit: int = 20) -> dict:
    """List documents of one type, newest first, with their status.

    Args:
        doc_type: A document type such as "LEASE", "FLOOR_PLAN" or "PROPERTY_FLYER".
        limit: How many to return, at most 50.
    """
    wanted = doc_type.strip().upper()
    with SESSION_FACTORY() as session:
        rows = session.scalars(select(Document).where(Document.doc_type == wanted)
                               .order_by(Document.id.desc()).limit(limited(limit))).all()
        total = session.scalar(select(func.count()).where(Document.doc_type == wanted)) or 0
    return {"doc_type": wanted, "total": total,
            "documents": [{"id": d.id, "file_name": d.file_name, "status": d.status} for d in rows]}
