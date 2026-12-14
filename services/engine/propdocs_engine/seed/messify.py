"""Realistic shared-drive mess: filename patterns, typos, abbreviations and code corruption."""

from random import Random

from propdocs_core.constants import DocType

FILENAME_PATTERNS: dict[DocType, tuple[str, ...]] = {
    DocType.BROCHURE: ("{code} marketing brochure.pdf", "{label} Brochure FINAL.pdf", "brochure_{code}_v2.pdf"),
    DocType.FLYER: ("{code}_flyer_v2.pdf", "Leasing Flyer {label}.pdf", "FLYER - {code}.pdf"),
    DocType.SITE_PLAN: ("Site Plan - {code}.pdf", "{label} site plan rev3.pdf", "SITEPLAN_{code}.pdf"),
    DocType.FLOOR_PLAN: ("{code} floor plan.pdf", "floorplan {label} draft.pdf"),
    DocType.AERIAL_PHOTO: ("{code} aerial.pdf", "Aerial {label} 2023.pdf"),
    DocType.LEASE: (
        "{code} lease agreement.pdf", "LEASE {code} executed scans.pdf", "{label} Lease FINAL v2 scans.pdf",
    ),
    DocType.RENT_ROLL: ("rent roll {code} Q3.pdf", "{label} RentRoll.pdf"),
    DocType.TAX_BILL: ("{zip} {code} tax receipt scan.pdf", "Tax Bill {label}.pdf"),
    DocType.INSPECTION_REPORT: ("FINAL {code} - inspection report v3.pdf", "{label} inspection.pdf"),
    DocType.TITLE_REPORT: ("{code} title report.pdf", "Title Commitment {label}.pdf"),
    DocType.SURVEY: ("ALTA survey {code}.pdf", "{label} survey copy.pdf"),
    DocType.ESTOPPEL: ("estoppel {code} signed.pdf", "{label} Estoppel.pdf"),
}
TYPE_WORD_TYPOS: dict[str, str] = {
    "lease": "leas", "brochure": "brochre", "inspection": "inspction", "survey": "survy", "flyer": "flyr",
}
LONG_FORMS: dict[str, str] = {
    "St": "Street", "Ave": "Avenue", "Blvd": "Boulevard", "Dr": "Drive", "Rd": "Road", "Pl": "Place",
    "NE": "Northeast", "NW": "Northwest", "SE": "Southeast", "SW": "Southwest", "N": "North", "S": "South",
}
MESSY_FOLDERS = ("Old", "2023 scans", "misc", "TO SORT", "Leasing/Archive", "Marketing/Final", "Downloads copy")


def pick_pattern(rng: Random, doc_type: DocType, with_code: bool) -> str:
    patterns = FILENAME_PATTERNS[doc_type]
    usable = [p for p in patterns if ("{code}" in p) == with_code] or list(patterns)
    return rng.choice(usable)


def drop_letter(rng: Random, word: str) -> str:
    if len(word) < 5:
        return word
    i = rng.randint(1, len(word) - 2)
    return word[:i] + word[i + 1 :]


def long_form_address(number: str, street: str) -> str:
    return " ".join([number, *(LONG_FORMS.get(tok, tok) for tok in street.split())])


def mangled_label(rng: Random, number: str, street: str) -> str:
    """Address label as a human would type it: typos, long/short forms, no code."""
    words = long_form_address(number, street).split() if rng.random() < 0.5 else [number, *street.split()]
    named = [i for i, w in enumerate(words[1:], start=1) if w.isalpha() and len(w) >= 5]
    if named and rng.random() < 0.7:
        i = rng.choice(named)
        words[i] = drop_letter(rng, words[i])
    return " ".join(words)


def corrupt_code(rng: Random, code: str) -> str:
    """One digit changed, two adjacent digits swapped, or a zero typed as letter O."""
    zip_part, tail = code.split("-")
    chars = list(tail)
    mode = rng.choice(("SUBSTITUTE", "SWAP", "LETTER_O"))
    if mode == "LETTER_O" and "0" in chars:
        chars[chars.index("0")] = "O"
    elif mode == "SWAP":
        i = rng.randint(0, len(chars) - 2)
        if chars[i] == chars[i + 1]:
            chars[i] = str((int(chars[i]) + 1) % 10)
        else:
            chars[i], chars[i + 1] = chars[i + 1], chars[i]
    else:
        i = rng.randint(0, len(chars) - 1)
        chars[i] = str((int(chars[i]) + rng.randint(1, 9)) % 10)
    return f"{zip_part}-{''.join(chars)}"


def apply_typos(rng: Random, file_name: str) -> str:
    stem, ext = file_name.rsplit(".", 1)
    for word, typo in TYPE_WORD_TYPOS.items():
        if word in stem.lower() and rng.random() < 0.25:
            idx = stem.lower().index(word)
            stem = stem[:idx] + typo + stem[idx + len(word) :]
    if rng.random() < 0.3:
        stem = stem.replace(" ", "_")
    if rng.random() < 0.15:
        stem = stem.upper()
    return f"{stem}.{ext}"
