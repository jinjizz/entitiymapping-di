"""Fuzzy address similarity between a property and a document's normalised text."""

from functools import lru_cache

from rapidfuzz import fuzz

from propdocs_core.text import normalize

MISSING_NUMBER_PENALTY = 0.6
NUMBER_WINDOW = 12  # characters around the aligned address where its house number must appear
CACHED_ADDRESSES = 200_000


@lru_cache(maxsize=CACHED_ADDRESSES)
def _normalised(street_number: str, street_name: str) -> tuple[str, str]:
    """(whole address, house number), normalised once per property rather than once per comparison."""
    return normalize(f"{street_number} {street_name}"), normalize(street_number)


def _has_number(number: str, text: str, start: int, end: int) -> bool:
    """The house number stands as a whole word within a few characters of ``text[start:end]``."""
    if not number:
        return False
    left, right = max(0, start - NUMBER_WINDOW), min(len(text), end + NUMBER_WINDOW)
    left = text.rfind(" ", 0, left) + 1  # whole words only: "14521" must not pass for "4521"
    right = text.find(" ", right)
    return f" {number} " in f" {text[left:right if right != -1 else len(text)]} "


def locate_address(street_number: str, street_name: str, doc_text_norm: str) -> tuple[float, int, int]:
    """(similarity, start, end): how well the address matches and where in the text the best match is.

    The house number must appear as a whole word beside the matched street, otherwise the score is penalised: a
    street name alone is weak evidence (many properties share a street), and in a long document the same number can
    turn up somewhere unrelated."""
    target, number = _normalised(street_number, street_name)
    best = fuzz.partial_ratio_alignment(target, doc_text_norm) if target and doc_text_norm else None
    if best is None:
        return 0.0, 0, 0
    score = best.score / 100.0
    if not _has_number(number, doc_text_norm, best.dest_start, best.dest_end):
        score *= MISSING_NUMBER_PENALTY
    return round(score, 4), best.dest_start, best.dest_end


def address_similarity(street_number: str, street_name: str, doc_text_norm: str) -> float:
    """0..1. Best partial alignment of the normalised address inside the document text."""
    return locate_address(street_number, street_name, doc_text_norm)[0]
