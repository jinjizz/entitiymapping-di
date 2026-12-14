"""Rule-based document type classifier over filename + extracted text (typo tolerant)."""

import re

from rapidfuzz import fuzz

from propdocs_core.constants import DocType

# Ordered: more specific phrases first.
DOC_TYPE_KEYWORDS: tuple[tuple[DocType, tuple[str, ...]], ...] = (
    (DocType.RENT_ROLL, ("rent roll",)),
    (DocType.SITE_PLAN, ("site plan",)),
    (DocType.FLOOR_PLAN, ("floor plan",)),
    (DocType.AERIAL_PHOTO, ("aerial",)),
    (DocType.TITLE_REPORT, ("title report", "title commitment")),
    (DocType.INSPECTION_REPORT, ("inspection",)),
    (DocType.TAX_BILL, ("tax receipt", "tax bill", "property tax")),
    (DocType.ESTOPPEL, ("estoppel",)),
    (DocType.SURVEY, ("survey",)),
    (DocType.BROCHURE, ("brochure", "offering memorandum")),
    (DocType.FLYER, ("flyer", "flier")),
    (DocType.LEASE, ("lease agreement", "lease")),
)
FUZZY_MIN_SCORE = 88
_SPLIT = re.compile(r"[^a-z0-9]+")


def _normalize(value: str) -> str:
    return " ".join(_SPLIT.split(value.lower())).strip()


def classify_doc_type(file_name: str, text: str) -> DocType:
    """Title line of the text wins; filename is the fallback. Fuzzy match tolerates 'leas', 'brochre'."""
    head = _normalize(text[:300])
    name = _normalize(file_name.rsplit(".", 1)[0])
    for haystack in (head, name):
        if not haystack:
            continue
        for doc_type, phrases in DOC_TYPE_KEYWORDS:
            if any(phrase in haystack for phrase in phrases):
                return doc_type
        for doc_type, phrases in DOC_TYPE_KEYWORDS:
            if any(fuzz.partial_ratio(phrase, haystack) >= FUZZY_MIN_SCORE for phrase in phrases):
                return doc_type
    return DocType.UNKNOWN
