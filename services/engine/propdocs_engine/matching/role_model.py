"""Learns, from reviewers' decisions, which address in a document is the one it is about.

The cue list in ``address_roles`` knows the common labels. Every organisation also has its own wording: a heading
with no label at all, "rent is payable to ...", a letterhead. When a reviewer files a document, the address of the
property they chose is an example of a subject and every other address of ours in it is an example of something else.
A logistic regression over the words around an address learns the difference.

It is deliberately small. It trains in seconds on a CPU, is stored as plain numbers (no pickles), and a decision can
be explained by naming the words that made it. It only speaks where the cue list is silent, and only when it is as
sure as the calibration set shows it needs to be; otherwise the address stays unlabelled and a person decides.
"""

import hashlib
import json
import math
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from random import Random

from propdocs_core.constants import AddressRole
from propdocs_core.evaluation import precision_lower_bound

WINDOW = 9  # words looked at on each side of an address
NEAR = 3  # words this close also count by themselves, with their side
HEAD_WORDS = 14  # an address this early is in the heading or the letterhead
MIN_CLAIM = 0.90  # never call an address the subject, or not the subject, on less than this
MIN_FAMILIAR = 0.6  # share of the closest words the model must know
MIN_EXAMPLES = 40  # of each kind; fewer teach phrases, not patterns
MIN_FEATURE_COUNT = 3
MAX_FEATURES = 4_000
EPOCHS, LEARNING_RATE, L2 = 25, 0.25, 1e-4
TARGET_PRECISION = 0.99
MIN_PROVEN_PRECISION = 0.95  # what the calibration set must demonstrate, not merely show

Example = tuple[list[str], bool]  # (features, this address is the subject)


def context_features(words: Sequence[str], start: int, end: int) -> list[str]:
    """What surrounds the address at ``words[start:end]``. The address itself is never a feature: the model must
    learn how documents talk, not which properties are popular."""
    def mask(word: str) -> str:
        return "#" if any(ch.isdigit() for ch in word) else word

    left = [mask(w) for w in words[max(0, start - WINDOW):start]]
    right = [mask(w) for w in words[end:end + WINDOW]]
    features = {f"before:{w}" for w in left} | {f"after:{w}" for w in right}
    features |= {f"just before:{w}" for w in left[-NEAR:]} | {f"just after:{w}" for w in right[:NEAR]}
    features |= {f"before:{a} {b}" for a, b in zip(left, left[1:], strict=False)}
    features |= {f"after:{a} {b}" for a, b in zip(right, right[1:], strict=False)}
    features.add("in the heading" if start < HEAD_WORDS else "in the body")
    return sorted(features)


@dataclass
class RoleModel:
    """Learned weights plus the two calibrated limits outside which it speaks."""

    bias: float
    weights: dict[str, float]
    subject_from: float | None = None  # at or above this probability: SUBJECT. None: never says so
    other_below: float | None = None  # at or below this probability: OTHER_PARTY. None: never says so
    trained_on: dict = field(default_factory=dict)

    def probability(self, features: Iterable[str]) -> float:
        """How likely the address with this context is the document's subject."""
        total = self.bias + sum(self.weights.get(f, 0.0) for f in features)
        return 1 / (1 + math.exp(-max(min(total, 30.0), -30.0)))

    def is_familiar(self, features: Sequence[str]) -> bool:
        """Whether the model has met enough of this wording to have an opinion. Confidence on unfamiliar text is
        the classic way a classifier fails quietly: a few known words outvote a sentence it has never seen."""
        words = [f for f in features if f.startswith(("just before:", "just after:"))]
        known = sum(f in self.weights for f in words)
        return bool(words) and known / len(words) >= MIN_FAMILIAR

    def role(self, features: Sequence[str]) -> AddressRole:
        """SUBJECT or OTHER_PARTY when sure enough, else UNLABELLED."""
        if not self.is_familiar(features):
            return AddressRole.UNLABELLED
        p = self.probability(features)
        if self.subject_from is not None and p >= self.subject_from:
            return AddressRole.SUBJECT
        if self.other_below is not None and p <= self.other_below:
            return AddressRole.OTHER_PARTY
        return AddressRole.UNLABELLED

    def why(self, features: Sequence[str], top: int = 3) -> list[str]:
        """The surrounding words that weighed most, for the reviewer and the audit log."""
        known = [f for f in features if f in self.weights]
        return sorted(known, key=lambda f: -abs(self.weights[f]))[:top]

    def to_json(self) -> dict:
        """Serialisable form, stored in the model registry beside the match weights."""
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict | None) -> "RoleModel | None":
        """Inverse of ``to_json``; None stays None."""
        return cls(**data) if data else None


def _fit(examples: Sequence[Example], seed: int) -> RoleModel:
    """Logistic regression by stochastic gradient descent, classes weighted equally."""
    counts = Counter(f for features, _ in examples for f in features)
    known = {f for f, n in counts.most_common(MAX_FEATURES) if n >= MIN_FEATURE_COUNT}
    data = [([f for f in features if f in known], label) for features, label in examples]
    positives = sum(label for _, label in data)
    weight_of = {True: len(data) / (2 * positives), False: len(data) / (2 * (len(data) - positives))}
    model, rng = RoleModel(0.0, dict.fromkeys(sorted(known), 0.0)), Random(seed)
    for epoch in range(EPOCHS):
        rate = LEARNING_RATE / (1 + epoch * 0.3)
        rng.shuffle(data)
        for features, label in data:
            step = rate * weight_of[label] * (label - model.probability(features))
            model.bias += step
            for f in features:
                model.weights[f] += step - rate * L2 * model.weights[f]
    model.bias = round(model.bias, 5)
    model.weights = {f: round(w, 5) for f, w in model.weights.items() if abs(w) > 1e-3}
    return model


def _limit(scored: list[tuple[float, bool]]) -> float | None:
    """The lowest score from which the calibration set proves the claim right often enough."""
    ranked = sorted(scored, key=lambda item: -item[0])
    best, right = None, 0
    for i, (score, correct) in enumerate(ranked, start=1):
        right += correct
        if i < len(ranked) and ranked[i][0] == score:
            continue
        if right / i >= TARGET_PRECISION and precision_lower_bound(right, i) >= MIN_PROVEN_PRECISION:
            best = score
    return best


def train(examples: Sequence[Example], calibration: Sequence[Example], seed: int = 42) -> RoleModel | None:
    """Fit on ``examples`` and set the limits on ``calibration``. None when there is too little to learn from."""
    kinds = Counter(label for _, label in examples)
    if min(kinds[True], kinds[False]) < MIN_EXAMPLES:
        return None
    model = _fit(examples, seed)
    scored = [(model.probability(features), label) for features, label in calibration]
    subject_from = _limit(scored)
    other = _limit([(1 - p, not label) for p, label in scored])
    # An easy calibration set would accept a coin flip. Whatever it says, a claim needs real confidence.
    model.subject_from = max(subject_from, MIN_CLAIM) if subject_from is not None else None
    model.other_below = min(1 - other, 1 - MIN_CLAIM) if other is not None else None
    model.trained_on = {"examples": len(examples), "subjects": kinds[True], "calibration": len(calibration)}
    return model if model.subject_from is not None or model.other_below is not None else None


def fingerprint(model: RoleModel | None) -> str:
    """Stable content hash, part of the matcher's version."""
    if model is None:
        return ""
    payload = json.dumps([model.bias, model.weights, model.subject_from, model.other_below], sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
