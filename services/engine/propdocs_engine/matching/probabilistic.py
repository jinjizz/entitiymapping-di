"""The Fellegi-Sunter scorer behind the same interface as the rule scorer: one is active at a time.

Blocking and feature extraction are shared with the rule scorer, so both see exactly the same candidate pairs and
the same evidence; only the weighting differs. That keeps a comparison between them honest.
"""

from propdocs_engine.matching.fellegi_sunter import FellegiSunterModel
from propdocs_engine.matching.scorer import Candidate, DocumentInput, Scorer

REASON_SIGNALS = 3
REASON_MAX_CHARS = 200


class ProbabilisticScorer:
    """Scores blocked candidates with a trained model; the score is the match probability."""

    def __init__(self, base: Scorer, model: FellegiSunterModel, auto_threshold: float | None = None) -> None:
        self.base, self.model = base, model
        self.version = model.version
        self.auto_threshold = auto_threshold  # calibrated for this model's probabilities at training time

    def score(self, doc: DocumentInput, top_k: int) -> list[Candidate]:
        """The top_k candidates by match probability, each carrying its match-weight breakdown."""
        scored = [self._rescore(c) for c in self.base.candidates(doc)]
        scored.sort(key=lambda c: c.score, reverse=True)
        return scored[:top_k]

    def _rescore(self, candidate: Candidate) -> Candidate:
        probability, breakdown = self.model.explain(candidate.features)
        total = sum(row["bits"] for row in breakdown)
        top = [r for r in breakdown if r["signal"] != "prior" and r["bits"] != 0][:REASON_SIGNALS]
        reason = f"{total:+.1f} bits: " + ", ".join(f"{r['label']} {r['bits']:+.1f}" for r in top)
        features = {**candidate.features, "match_weight": breakdown, "total_bits": round(total, 2),
                    "rules_score": candidate.score, "matcher": self.version}
        return Candidate(candidate.property_id, round(probability, 4), reason[:REASON_MAX_CHARS], features)
