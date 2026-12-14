"""Offline evaluation against labelled truth: where should the auto-accept threshold sit?

In the demo the labels come from the generator's hidden ground truth. In production the same
function runs on human decisions (APPROVED / corrected assignments) as the label source."""

import csv
import zlib
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.constants import DocStatus
from propdocs_core.models import Document, MatchCandidate, Source

CURVE_START, CURVE_END, CURVE_STEP = 0.40, 1.00, 0.01
HOLDOUT_BUCKETS = 5  # crc32(path) % 5 == 0 -> ~20% held out, never used to pick the threshold


def load_truth(path: Path) -> dict[tuple[str, str], int | None]:
    with path.open(encoding="utf-8") as handle:
        return {
            (row["source_dir"], row["rel_path"]): int(row["true_property_id"]) if row["true_property_id"] else None
            for row in csv.DictReader(handle)
        }


def is_holdout(key: tuple[str, str]) -> bool:
    return zlib.crc32("/".join(key).encode("utf-8")) % HOLDOUT_BUCKETS == 0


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


def threshold_curve(predictions: list[tuple[float, bool]]) -> list[dict]:
    """Precision/recall of 'auto-accept everything scoring >= t' for each t."""
    linkable = sum(1 for _, correct in predictions if correct)
    curve = []
    steps = round((CURVE_END - CURVE_START) / CURVE_STEP) + 1
    for i in range(steps):
        threshold = round(CURVE_START + i * CURVE_STEP, 2)
        accepted = [correct for score, correct in predictions if score >= threshold]
        tp = sum(accepted)
        curve.append({
            "threshold": threshold,
            "accepted": len(accepted),
            "precision": round(tp / len(accepted), 4) if accepted else 1.0,
            "recall": round(tp / linkable, 4) if linkable else 0.0,
        })
    return curve


def recommend_threshold(curve: list[dict], target_precision: float = 0.99) -> float | None:
    """Lowest threshold whose precision meets the target: maximise automation at a fixed error rate."""
    ok = [p["threshold"] for p in curve if p["precision"] >= target_precision and p["accepted"] > 0]
    return min(ok) if ok else None


def _point(predictions: list[tuple[float, bool]], threshold: float) -> dict:
    return next(p for p in threshold_curve(predictions) if abs(p["threshold"] - threshold) < 1e-9)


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
        "holdout_at_live": _point(holdout, live) if holdout else None,
        "holdout_at_recommended": _point(holdout, recommended) if holdout and recommended else None,
        "label_source": "SYNTHETIC_GROUND_TRUTH",
    }
