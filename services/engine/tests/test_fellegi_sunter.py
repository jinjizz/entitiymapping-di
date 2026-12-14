"""Fellegi-Sunter: weights, probabilities, explanations, supervised and EM training, threshold calibration."""

import math
import random

import pytest

from propdocs_engine.matching.fellegi_sunter import (
    COMPARISONS,
    NULL_LEVEL,
    FellegiSunterModel,
    comparison_vector,
    estimate_u,
    probability_from_bits,
    train_em,
    train_supervised,
)
from propdocs_engine.pipeline.train import _beats, calibrate

STRONG = {"code": "CODE_EXACT", "code_location": "FILENAME", "address": 0.97, "zip": "ZIP_MATCH", "alias": False}
WEAK = {"code": None, "address": 0.1, "zip": "ZIP_MISMATCH", "alias": False}


def _simulate(n: int, share: float, seed: int = 7) -> tuple[list, list, list]:
    """Blocked pairs where true matches mostly agree and non-matches mostly do not."""
    rng = random.Random(seed)
    matches, blocked = [], []
    for _ in range(n):
        is_match = rng.random() < share
        vector = tuple(
            (0 if rng.random() < 0.8 else len(c.levels) - 1) if is_match
            else (len(c.levels) - 1 if rng.random() < 0.9 else 0)
            for c in COMPARISONS
        )
        blocked.append(vector)
        if is_match:
            matches.append(vector)
    randoms = [tuple(len(c.levels) - 1 if rng.random() < 0.97 else 0 for c in COMPARISONS) for _ in range(n)]
    return blocked, matches, randoms


def test_comparison_vector_levels_and_missing_postcode() -> None:
    assert comparison_vector(STRONG) == (0, 0, 0, 1)
    assert comparison_vector({**WEAK, "zip": "ZIP_MISSING"})[2] == NULL_LEVEL


def test_probability_is_stable_at_extremes() -> None:
    assert probability_from_bits(0) == 0.5
    assert probability_from_bits(2000) == 1.0
    assert probability_from_bits(-2000) == 0.0
    assert math.isclose(probability_from_bits(1), 2 / 3)


def test_supervised_model_separates_and_explains() -> None:
    blocked, matches, randoms = _simulate(2000, 0.2)
    model = train_supervised(matches, len(blocked), estimate_u(randoms))
    strong, rows = model.explain(STRONG)
    weak, _ = model.explain(WEAK)
    assert strong > 0.99 and weak < 0.01
    assert rows[-1]["signal"] == "prior"
    assert all(r["bits"] > 0 for r in rows if r["signal"] in ("code", "address", "zip"))
    assert 0.15 < model.prior < 0.25


def test_missing_signal_contributes_no_evidence() -> None:
    blocked, matches, randoms = _simulate(1000, 0.3)
    model = train_supervised(matches, len(blocked), estimate_u(randoms))
    zip_row = next(r for r in model.explain({**STRONG, "zip": "ZIP_MISSING"})[1] if r["signal"] == "zip")
    assert zip_row == {"signal": "zip", "label": "Postcode", "level": "absent", "bits": 0.0}


def test_em_recovers_agreement_as_evidence_for_a_match() -> None:
    blocked, _, randoms = _simulate(3000, 0.25)
    model, iterations = train_em(blocked, estimate_u(randoms))
    assert iterations >= 1
    assert model.level_weight("code", 0) > 0 > model.level_weight("code", 4)
    assert 0.1 < model.prior < 0.4


def test_version_is_a_stable_content_hash() -> None:
    blocked, matches, randoms = _simulate(500, 0.2)
    a = train_supervised(matches, len(blocked), estimate_u(randoms))
    b = FellegiSunterModel.from_json(a.to_json())
    assert a.version == b.version and a.version.startswith("fs-")


def test_training_refuses_empty_inputs() -> None:
    with pytest.raises(ValueError):
        train_em([], {})
    with pytest.raises(ValueError):
        train_supervised([], 0, {})


def test_calibrate_picks_lowest_threshold_meeting_precision() -> None:
    scored = [(0.999, True), (0.998, True), (0.99, True), (0.95, False), (0.9, True)]
    assert calibrate(scored, 0.99) == 0.99
    assert calibrate(scored, 0.75) == 0.9
    assert calibrate([(0.5, False)], 0.99) is None


def test_promotion_requires_more_automation_without_losing_precision() -> None:
    champion = {"holdout": {"precision": 1.0, "recall": 0.4}}
    assert _beats({"holdout": {"precision": 1.0, "recall": 0.9}}, champion)
    assert not _beats({"holdout": {"precision": 0.97, "recall": 0.95}}, champion)
    assert not _beats({"holdout": {"precision": 1.0, "recall": 0.4}}, champion)
    assert not _beats({"holdout": None}, champion)
