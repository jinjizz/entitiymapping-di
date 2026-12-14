"""Text normalisation shared by property addresses and document text, so both sides compare equally."""

import re

# USPS-style canonical short forms.
STREET_SUFFIXES: dict[str, str] = {
    "street": "st", "str": "st", "avenue": "ave", "av": "ave", "boulevard": "blvd",
    "drive": "dr", "road": "rd", "place": "pl", "way": "way", "lane": "ln", "court": "ct",
    "parkway": "pkwy", "highway": "hwy",
}
DIRECTIONALS: dict[str, str] = {
    "north": "n", "south": "s", "east": "e", "west": "w",
    "northeast": "ne", "northwest": "nw", "southeast": "se", "southwest": "sw",
}
NOISE_TOKENS: frozenset[str] = frozenset(
    {"final", "draft", "copy", "scan", "scans", "scanned", "v1", "v2", "v3", "v4", "new", "old", "pdf", "rev"}
)
CANONICAL: dict[str, str] = {**STREET_SUFFIXES, **DIRECTIONALS}

_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_ZIPCODE = re.compile(r"(?<!\d)(98\d{3})(?!\d)")


def tokens(value: str) -> list[str]:
    return [tok for tok in _NON_ALNUM.split(value.lower()) if tok]


def normalize(value: str, drop_noise: bool = False) -> str:
    out = []
    for tok in tokens(value):
        if drop_noise and tok in NOISE_TOKENS:
            continue
        out.append(CANONICAL.get(tok, tok))
    return " ".join(out)


def find_zipcodes(value: str) -> set[str]:
    return set(_ZIPCODE.findall(value))
