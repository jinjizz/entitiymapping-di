"""Pure evaluation helpers shared by the engine (model training and promotion) and the API (calibration page).

A fixed ~20% of documents, chosen by a hash of their path, is held out: never used to fit weights or pick a
threshold, only to report how a choice performs on documents it has not seen."""

import csv
import math
import zlib
from pathlib import Path

CURVE_START, CURVE_END, CURVE_STEP = 0.40, 1.00, 0.01
HOLDOUT_BUCKETS = 5  # crc32(path) % 5 == 0 -> ~20% held out, never used to pick the threshold
TARGET_PRECISION = 0.99


def load_truth(path: Path) -> dict[tuple[str, str], int | None]:
    with path.open(encoding="utf-8") as handle:
        return {
            (row["source_dir"], row["rel_path"]): int(row["true_property_id"]) if row["true_property_id"] else None
            for row in csv.DictReader(handle)
        }


def is_holdout(key: tuple[str, str]) -> bool:
    return zlib.crc32("/".join(key).encode("utf-8")) % HOLDOUT_BUCKETS == 0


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


def precision_lower_bound(correct: int, accepted: int, confidence: float = 0.95) -> float:
    """How bad precision could really be, given this few documents (one-sided Clopper-Pearson bound).

    59 right out of 59 looks like 100%, but it only shows, with 95% confidence, that precision is above 95%.
    Three hundred without a mistake are needed to claim 99%."""
    if accepted <= 0 or correct <= 0:
        return 0.0

    def chance_of_at_least(p: float) -> float:
        log_p, log_q = math.log(p), math.log1p(-p)
        return math.fsum(math.exp(math.lgamma(accepted + 1) - math.lgamma(k + 1) - math.lgamma(accepted - k + 1)
                                  + k * log_p + (accepted - k) * log_q) for k in range(correct, accepted + 1))

    low, high = 1e-9, 1 - 1e-12
    for _ in range(60):
        middle = (low + high) / 2
        low, high = (middle, high) if chance_of_at_least(middle) < 1 - confidence else (low, middle)
    return round(low, 4)


def recommend_threshold(curve: list[dict], target_precision: float = TARGET_PRECISION) -> float | None:
    """Lowest threshold whose precision meets the target: maximise automation at a fixed error rate."""
    ok = [p["threshold"] for p in curve if p["precision"] >= target_precision and p["accepted"] > 0]
    return min(ok) if ok else None


def point_at(predictions: list[tuple[float, bool]], threshold: float) -> dict:
    return next(p for p in threshold_curve(predictions) if abs(p["threshold"] - threshold) < 1e-9)
