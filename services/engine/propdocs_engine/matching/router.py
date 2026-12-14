"""Routing policy: turn ranked candidates into a status. Thresholds come from config."""

import hashlib
import json
from dataclasses import dataclass

from propdocs_core.config import SETTINGS
from propdocs_core.constants import DocStatus
from propdocs_engine.matching.scorer import Candidate


@dataclass(frozen=True)
class RouteDecision:
    status: DocStatus
    note: str


def policy_version(auto_threshold: float | None = None) -> str:
    """A short hash of the routing thresholds, recorded on every engine decision."""
    policy = {"auto": auto_threshold or SETTINGS.AUTO_ACCEPT_THRESHOLD, "review": SETTINGS.REVIEW_THRESHOLD,
              "margin": SETTINGS.AMBIGUITY_MARGIN, "top_k": SETTINGS.TOP_K_CANDIDATES}
    return "policy-" + hashlib.sha256(json.dumps(policy, sort_keys=True).encode("utf-8")).hexdigest()[:8]


def route(candidates: list[Candidate], auto_threshold: float | None = None) -> RouteDecision:
    """Auto-accept, review or reject. ``auto_threshold`` overrides the configured one: a trained model
    carries the threshold calibrated for its own scores."""
    auto = auto_threshold or SETTINGS.AUTO_ACCEPT_THRESHOLD
    if not candidates:
        return RouteDecision(DocStatus.REJECTED, "no candidates")
    top = candidates[0].score
    runner_up = candidates[1].score if len(candidates) > 1 else 0.0

    if top >= SETTINGS.REVIEW_THRESHOLD and top - runner_up < SETTINGS.AMBIGUITY_MARGIN:
        return RouteDecision(DocStatus.NEEDS_REVIEW, f"ambiguous: top-2 gap {top - runner_up:.2f}")
    if top >= auto:
        return RouteDecision(DocStatus.AUTO_ACCEPTED, f"score {top:.4f} >= {auto}")
    if top >= SETTINGS.REVIEW_THRESHOLD:
        return RouteDecision(DocStatus.NEEDS_REVIEW, f"score {top:.2f} in review band")
    return RouteDecision(DocStatus.REJECTED, f"score {top:.2f} < {SETTINGS.REVIEW_THRESHOLD}")
