"""Routing policy: turn ranked candidates into a status. Thresholds come from config."""

from dataclasses import dataclass

from propdocs_core.config import SETTINGS
from propdocs_core.constants import DocStatus
from propdocs_engine.matching.scorer import Candidate


@dataclass(frozen=True)
class RouteDecision:
    status: DocStatus
    note: str


def route(candidates: list[Candidate]) -> RouteDecision:
    if not candidates:
        return RouteDecision(DocStatus.REJECTED, "no candidates")
    top = candidates[0].score
    runner_up = candidates[1].score if len(candidates) > 1 else 0.0

    if top >= SETTINGS.REVIEW_THRESHOLD and top - runner_up < SETTINGS.AMBIGUITY_MARGIN:
        return RouteDecision(DocStatus.NEEDS_REVIEW, f"ambiguous: top-2 gap {top - runner_up:.2f}")
    if top >= SETTINGS.AUTO_ACCEPT_THRESHOLD:
        return RouteDecision(DocStatus.AUTO_ACCEPTED, f"score {top:.2f} >= {SETTINGS.AUTO_ACCEPT_THRESHOLD}")
    if top >= SETTINGS.REVIEW_THRESHOLD:
        return RouteDecision(DocStatus.NEEDS_REVIEW, f"score {top:.2f} in review band")
    return RouteDecision(DocStatus.REJECTED, f"score {top:.2f} < {SETTINGS.REVIEW_THRESHOLD}")
