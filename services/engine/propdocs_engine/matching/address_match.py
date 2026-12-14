"""Fuzzy address similarity between a property and a document's normalised text."""

import re

from rapidfuzz import fuzz

from propdocs_core.text import normalize

MISSING_NUMBER_PENALTY = 0.6


def address_similarity(street_number: str, street_name: str, doc_text_norm: str) -> float:
    """0..1. Best partial alignment of the normalised address inside the document text.

    The house number must appear as a whole token, otherwise the score is penalised:
    a street name alone is weak evidence (many properties share a street).
    """
    if not doc_text_norm:
        return 0.0
    target = normalize(f"{street_number} {street_name}")
    score = fuzz.partial_ratio(target, doc_text_norm) / 100.0
    if not re.search(rf"(?<!\d){re.escape(street_number)}(?!\d)", doc_text_norm):
        score *= MISSING_NUMBER_PENALTY
    return round(score, 4)
