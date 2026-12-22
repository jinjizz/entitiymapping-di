"""Routing policy: turn ranked candidates into a status. Thresholds come from config.

A high score is necessary for automatic filing, never sufficient. ``needs_person`` lists evidence that looks
strong and is known to mislead, whichever matcher produced the score.
"""

import hashlib
import json
from dataclasses import dataclass

from propdocs_core.config import SETTINGS
from propdocs_core.constants import AddressRole, CodeHitKind, DocStatus
from propdocs_engine.matching.scorer import ADDRESS_PRESENT, Candidate

POLICY_REVISION = 2  # raise it when the logic below changes, so audits can tell the policies apart


@dataclass(frozen=True)
class RouteDecision:
    status: DocStatus
    note: str


def policy_version(auto_threshold: float | None = None) -> str:
    """A short hash of the routing policy, recorded on every engine decision."""
    policy = {"auto": auto_threshold or SETTINGS.AUTO_ACCEPT_THRESHOLD, "review": SETTINGS.REVIEW_THRESHOLD,
              "margin": SETTINGS.AMBIGUITY_MARGIN, "top_k": SETTINGS.TOP_K_CANDIDATES, "revision": POLICY_REVISION}
    return "policy-" + hashlib.sha256(json.dumps(policy, sort_keys=True).encode("utf-8")).hexdigest()[:8]


def _corroborated(seen: dict) -> bool:
    """Two independent signals agree: a code in the file name or behind a label, and a labelled subject address."""
    return bool(seen.get("code") in (CodeHitKind.EXACT, CodeHitKind.PARCEL)
                and (seen.get("code_location") == "FILENAME" or seen.get("code_labelled"))
                and seen.get("address_role") == AddressRole.SUBJECT and seen.get("address_role_from") == "LABEL")


def needs_person(top: Candidate) -> str | None:
    """Why this match must not be filed automatically whatever its score, or None.

    A reviewer's alias or a verified duplicate settles it. A code or parcel number does, unless the document
    itself points elsewhere. An address does only when the document says it is the subject: a lease names the
    landlord's office too."""
    seen = top.features
    if not seen or seen.get("alias") or seen.get("duplicate"):
        return None
    if seen.get("subjects_named"):
        return f"names {seen['subjects_named']} of our properties as its subject"
    if seen.get("subject_elsewhere"):
        return "the document names a different property as its subject"
    if seen.get("also_mentions") and not _corroborated(seen):
        return "also mentions another of our properties, and nothing says why"
    if seen.get("code"):
        if seen.get("code_location") == "FOLDER" and (seen.get("address") or 0.0) < ADDRESS_PRESENT:
            return "only the folder name points here; nothing in the file confirms it"
        if (seen.get("code_location") == "TEXT" and not seen.get("code_labelled") and seen.get("other_party_named")
                and seen.get("address_role") != AddressRole.SUBJECT):
            return "its code is only mentioned, beside another of our properties"
        return None
    if seen.get("address_role") == AddressRole.SUBJECT:
        return None
    if seen.get("address_role") == AddressRole.UNLABELLED:
        return "address found, but nothing says it is the subject property"
    return "no code and no clear subject address"


def route(candidates: list[Candidate], auto_threshold: float | None = None) -> RouteDecision:
    """Auto-accept, review or reject. ``auto_threshold`` overrides the configured one: a trained model
    carries the threshold calibrated for its own scores."""
    auto = auto_threshold or SETTINGS.AUTO_ACCEPT_THRESHOLD
    if not candidates:
        return RouteDecision(DocStatus.REJECTED, "no candidates")
    best = candidates[0]
    top = best.score
    runner_up = max((c.score for c in candidates[1:] if not c.features.get("outranked")), default=0.0)

    if top >= SETTINGS.REVIEW_THRESHOLD and top - runner_up < SETTINGS.AMBIGUITY_MARGIN:
        return RouteDecision(DocStatus.NEEDS_REVIEW, f"ambiguous: top-2 gap {top - runner_up:.2f}")
    if top >= auto:
        if doubt := needs_person(best):
            return RouteDecision(DocStatus.NEEDS_REVIEW, doubt)
        return RouteDecision(DocStatus.AUTO_ACCEPTED, f"score {top:.4f} >= {auto}")
    if top >= SETTINGS.REVIEW_THRESHOLD:
        return RouteDecision(DocStatus.NEEDS_REVIEW, f"score {top:.2f} in review band")
    if best.features.get("other_party_named"):
        return RouteDecision(DocStatus.NEEDS_REVIEW, "names one of our properties, but only as another party's address")
    return RouteDecision(DocStatus.REJECTED, f"score {top:.2f} < {SETTINGS.REVIEW_THRESHOLD}")
