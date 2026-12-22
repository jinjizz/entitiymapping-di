"""Probabilistic record linkage (Fellegi-Sunter), the model behind tools such as Splink.

Each document/property pair is reduced to a comparison vector: for every comparison (code, address, postcode,
alias) the pair falls into exactly one level. A level carries two probabilities learned from the data:

- ``m``: P(level | the pair is a true match)
- ``u``: P(level | the pair is not a match)

Its match weight is ``log2(m / u)`` bits: positive evidence for a match, negative against. A pair's total
weight is the prior ``log2(lambda / (1 - lambda))`` plus the weight of each level, and the match probability is
``2^w / (1 + 2^w)``. Every decision therefore comes with a per-signal breakdown a reviewer can read.

Training:

1. ``u`` from random document/property pairs, which are almost all non-matches.
2. ``m`` and ``lambda`` from labelled pairs when there are enough (reviewer decisions in production), else by
   expectation-maximisation over the blocked candidate pairs with ``u`` held fixed. EM is the unsupervised
   fallback; it can latch onto the blocking key (pairs are blocked on postcode, so almost every candidate
   "agrees" on it), which is why labels win whenever they exist.

A null level (the signal is absent, e.g. no postcode in the document) scores 0 bits: missing evidence is
neither for nor against.
"""

import hashlib
import json
import math
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field

from propdocs_core.constants import CodeHitKind
from propdocs_engine.matching.role_model import RoleModel, fingerprint

# Floors keep log-ratios finite when a level never occurs in one class of the training data.
PROBABILITY_FLOOR = 1e-4
PRIOR_FLOOR, PRIOR_CEILING = 1e-6, 0.5
EM_MAX_ITERATIONS = 50
EM_TOLERANCE = 1e-5
NULL_LEVEL = -1

Features = dict


@dataclass(frozen=True)
class Comparison:
    """One signal, cut into ordered levels from strongest agreement to strongest disagreement."""

    name: str
    label: str
    levels: tuple[str, ...]
    level_of: Callable[[Features], int]  # returns NULL_LEVEL when the signal is absent


def _code_level(f: Features) -> int:
    code, where = f.get("code"), f.get("code_location")
    if code == CodeHitKind.EXACT.value:
        return 0 if where in ("FILENAME", "FOLDER") else 1
    if code == CodeHitKind.PARCEL.value:
        return 2
    if code == CodeHitKind.NEAR.value:
        return 3
    return 4


def _address_level(f: Features) -> int:
    score = float(f.get("address") or 0.0)
    for level, floor in enumerate((0.95, 0.75, 0.5, 0.25)):
        if score >= floor:
            return level
    return 4


def _zip_level(f: Features) -> int:
    return {"ZIP_MATCH": 0, "ZIP_MISMATCH": 1}.get(f.get("zip"), NULL_LEVEL)


def _alias_level(f: Features) -> int:
    return 0 if f.get("alias") else 1


COMPARISONS: tuple[Comparison, ...] = (
    Comparison("code", "Property code", ("exact in file name or folder", "exact in text", "parcel number",
                                         "near-miss code", "no code"), _code_level),
    Comparison("address", "Street address", ("≥ 0.95", "≥ 0.75", "≥ 0.50", "≥ 0.25", "< 0.25"), _address_level),
    Comparison("zip", "Postcode", ("same", "different"), _zip_level),
    Comparison("alias", "Learned alias", ("reviewer-confirmed alias", "none"), _alias_level),
)


def comparison_vector(features: Features) -> tuple[int, ...]:
    """The level of every comparison for one pair."""
    return tuple(c.level_of(features) for c in COMPARISONS)


@dataclass
class FellegiSunterModel:
    """Learned parameters. ``m[name][level]`` and ``u[name][level]`` are probabilities per level."""

    prior: float
    m: dict[str, list[float]]
    u: dict[str, list[float]]
    trained_on: dict = field(default_factory=dict)
    roles: RoleModel | None = None  # learned reading of whose address it is; optional

    @property
    def version(self) -> str:
        """Stable content hash: the same parameters always give the same version string."""
        payload = json.dumps({"prior": self.prior, "m": self.m, "u": self.u}, sort_keys=True) + fingerprint(self.roles)
        return "fs-" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:10]

    def to_json(self) -> dict:
        """Serialisable form, stored in the model registry."""
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict) -> "FellegiSunterModel":
        """Inverse of ``to_json``."""
        return cls(prior=data["prior"], m=data["m"], u=data["u"], trained_on=data.get("trained_on", {}),
                   roles=RoleModel.from_json(data.get("roles")))

    def level_weight(self, comparison: str, level: int) -> float:
        """log2(m/u) for one level, in bits; 0 for a null level."""
        if level == NULL_LEVEL:
            return 0.0
        return math.log2(self.m[comparison][level] / self.u[comparison][level])

    def explain(self, features: Features) -> tuple[float, list[dict]]:
        """Match probability and the per-signal breakdown, strongest evidence first."""
        prior_bits = math.log2(self.prior / (1 - self.prior))
        total = prior_bits
        rows = []
        for comp, level in zip(COMPARISONS, comparison_vector(features), strict=True):
            bits = self.level_weight(comp.name, level)
            total += bits
            rows.append({"signal": comp.name, "label": comp.label,
                         "level": "absent" if level == NULL_LEVEL else comp.levels[level], "bits": round(bits, 2)})
        rows.sort(key=lambda r: abs(r["bits"]), reverse=True)
        rows.append({"signal": "prior", "label": "Prior odds", "level": f"λ = {self.prior:.4f}",
                     "bits": round(prior_bits, 2)})
        return probability_from_bits(total), rows


def probability_from_bits(bits: float) -> float:
    """Convert a total match weight to a probability without overflowing at either extreme."""
    if bits >= 0:
        return 1.0 / (1.0 + 2.0 ** (-bits))
    odds = 2.0**bits
    return odds / (1.0 + odds)


def _normalise(counts: list[float]) -> list[float]:
    floored = [max(c, 0.0) for c in counts]
    total = sum(floored)
    if total <= 0:
        return [1.0 / len(counts)] * len(counts)
    return [max(c / total, PROBABILITY_FLOOR) for c in floored]


def estimate_levels(vectors: Iterable[tuple[int, ...]]) -> dict[str, list[float]]:
    """Level frequencies per comparison with add-one smoothing: u from random pairs, m from labelled matches."""
    counts = {c.name: [1.0] * len(c.levels) for c in COMPARISONS}
    for vector in vectors:
        for comp, level in zip(COMPARISONS, vector, strict=True):
            if level != NULL_LEVEL:
                counts[comp.name][level] += 1
    return {name: _normalise(c) for name, c in counts.items()}


estimate_u = estimate_levels


def train_supervised(match_vectors: list[tuple[int, ...]], blocked_pairs: int,
                     u: dict[str, list[float]]) -> FellegiSunterModel:
    """m from the comparison vectors of known true pairs; the prior is their share of all blocked pairs."""
    if not match_vectors or blocked_pairs <= 0:
        raise ValueError("supervised training needs labelled matches")
    prior = min(max(len(match_vectors) / blocked_pairs, PRIOR_FLOOR), PRIOR_CEILING)
    return FellegiSunterModel(prior=prior, m=estimate_levels(match_vectors), u=u)


def _pair_likelihood(params: dict[str, list[float]], vector: tuple[int, ...]) -> float:
    likelihood = 1.0
    for comp, level in zip(COMPARISONS, vector, strict=True):
        if level != NULL_LEVEL:
            likelihood *= params[comp.name][level]
    return likelihood


def train_em(vectors: list[tuple[int, ...]], u: dict[str, list[float]], prior: float = 0.1,
             m: dict[str, list[float]] | None = None) -> tuple[FellegiSunterModel, int]:
    """Estimate m and the prior by EM over blocked pairs, holding u fixed. Returns (model, iterations)."""
    if not vectors:
        raise ValueError("EM needs at least one candidate pair")
    # Start m with the ordered levels favouring agreement: EM then refines it, and the ordering breaks the
    # label symmetry that would otherwise let EM swap the meaning of the two classes.
    m = m or {c.name: _normalise([2.0 ** -(i * 2) for i in range(len(c.levels))]) for c in COMPARISONS}
    iterations = 0
    while iterations < EM_MAX_ITERATIONS:
        iterations += 1
        m_counts = {c.name: [0.0] * len(c.levels) for c in COMPARISONS}
        posterior_sum = 0.0
        for vector in vectors:
            pm = prior * _pair_likelihood(m, vector)
            pu = (1 - prior) * _pair_likelihood(u, vector)
            posterior = pm / (pm + pu) if pm + pu > 0 else 0.0
            posterior_sum += posterior
            for comp, level in zip(COMPARISONS, vector, strict=True):
                if level != NULL_LEVEL:
                    m_counts[comp.name][level] += posterior
        new_m = {name: _normalise(counts) for name, counts in m_counts.items()}
        new_prior = min(max(posterior_sum / len(vectors), PRIOR_FLOOR), PRIOR_CEILING)
        delta = abs(new_prior - prior) + max(
            abs(a - b) for name in new_m for a, b in zip(new_m[name], m[name], strict=True)
        )
        m, prior = new_m, new_prior
        if delta < EM_TOLERANCE:
            break
    return FellegiSunterModel(prior=prior, m=m, u=u), iterations
