"""Offline evaluation against labelled truth: where should the auto-accept threshold sit?

In the demo the labels come from the generator's hidden ground truth. In production the same
function runs on human decisions (APPROVED / corrected assignments) as the label source."""

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.constants import DocStatus
from propdocs_core.evaluation import is_holdout, load_truth, point_at, recommend_threshold, threshold_curve
from propdocs_core.models import Document, MatchCandidate, Source


def labelled_predictions(
    session: Session, truth: dict[tuple[str, str], int | None]
) -> list[tuple[float, bool, bool]]:
    """(top score, top candidate is the true property, is holdout) for every scored document."""
    folder_of = {s.id: Path(s.root).name for s in session.scalars(select(Source))}
    rows = session.execute(
        select(Document, MatchCandidate)
        .join(MatchCandidate, (MatchCandidate.document_id == Document.id) & (MatchCandidate.rank == 1))
        .where(Document.status != DocStatus.ERROR)
    ).all()
    out = []
    for doc, top in rows:
        key = (folder_of[doc.source_id], doc.rel_path)
        if key in truth:
            out.append((top.score, top.property_id == truth[key], is_holdout(key)))
    return out


def evaluate(session: Session) -> dict:
    if not SETTINGS.GROUND_TRUTH_PATH.exists():
        return {"available": False}
    rows = labelled_predictions(session, load_truth(SETTINGS.GROUND_TRUTH_PATH))
    calibration = [(s, c) for s, c, h in rows if not h]
    holdout = [(s, c) for s, c, h in rows if h]
    curve = threshold_curve(calibration)
    recommended = recommend_threshold(curve, 0.99)
    live = round(SETTINGS.AUTO_ACCEPT_THRESHOLD, 2)
    return {
        "available": True,
        "labelled_documents": len(rows),
        "calibration_documents": len(calibration),
        "holdout_documents": len(holdout),
        "current_threshold": SETTINGS.AUTO_ACCEPT_THRESHOLD,
        "recommended_threshold_at_99": recommended,
        "curve": curve,
        "holdout_at_live": point_at(holdout, live) if holdout else None,
        "holdout_at_recommended": point_at(holdout, recommended) if holdout and recommended else None,
        "label_source": "SYNTHETIC_GROUND_TRUTH",
    }
