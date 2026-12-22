"""Fuzzy address similarity between a property and a document's normalised text."""

import re

from rapidfuzz import fuzz

from propdocs_core.text import normalize

MISSING_NUMBER_PENALTY = 0.6
NUMBER_WINDOW = 12  # characters around the aligned address where its house number must appear


def address_similarity(street_number: str, street_name: str, doc_text_norm: str) -> float:
    """0..1. Best partial alignment of the normalised address inside the document text.

    The house number must appear as a whole token beside the matched street, otherwise the score is penalised:
    a street name alone is weak evidence (many properties share a street), and in a long document the same number
    can turn up somewhere unrelated.
    """
    if not doc_text_norm:
        return 0.0
    target = normalize(f"{street_number} {street_name}")
    if not target:
        return 0.0
    best = fuzz.partial_ratio_alignment(target, doc_text_norm)
    if best is None:
        return 0.0
    score = best.score / 100.0
    nearby = doc_text_norm[max(0, best.dest_start - NUMBER_WINDOW):best.dest_end + NUMBER_WINDOW]
    number = normalize(street_number)
    if not number or not re.search(rf"(?<![a-z0-9]){re.escape(number)}(?![a-z0-9])", nearby):
        score *= MISSING_NUMBER_PENALTY
    return round(score, 4)
