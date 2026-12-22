"""Property-code detection: exact hits and near misses (one typo, swapped neighbours, O/0, I/1).

Nothing here knows what a code looks like. The formats are learned from the master list itself: "98103-004417"
becomes "five digits, separator, six digits", "BLD-0042" becomes "three letters, separator, four digits". A new
organisation loads its own list and the matcher adapts.

Lookups are dictionary probes. A code-like token is checked against every string one edit away from it (about 110
for an 11-digit code), so the cost does not grow with the number of properties.
"""

import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass

from propdocs_core.constants import CodeHitKind

MIN_CODE_CHARS = 4  # shorter codes ("B1") occur by chance everywhere; those properties match on address instead
MIN_NEAR_CHARS = 6  # below this, one edit reaches too many other codes to mean anything
MAX_FORMATS = 40

_DIGITS, _LETTERS = "0123456789", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_TO_DIGIT = {"O": "0", "I": "1", "L": "1"}
_TO_LETTER = {"0": "O", "1": "I"}
_SEPARATOR = r"[-_ /.]?"


@dataclass(frozen=True)
class CodeHit:
    property_id: int
    kind: CodeHitKind
    location: str  # FILENAME | FOLDER | TEXT
    raw: str


def canonical(value: str) -> str:
    """Letters and digits only, upper case: "98103-004417" and "98103 004417" are the same code."""
    return "".join(ch for ch in value.upper() if ch.isascii() and ch.isalnum())


def format_of(value: str) -> str:
    """The shape of a code: 9 for a digit, A for a letter, "-" for any separator."""
    shape = "".join("9" if ch.isdigit() else "A" if ch.isalpha() else "-" for ch in value.strip())
    return re.sub(r"-+", "-", shape).strip("-")


def _pattern(shape: str, lookalikes: bool) -> str:
    digit, letter = ("[0-9OoIl]", "[A-Za-z01]") if lookalikes else ("[0-9]", "[A-Za-z]")
    return "".join({"9": digit, "A": letter, "-": _SEPARATOR}[ch] for ch in shape)


def _compile(values: list[str], lookalikes: bool) -> list[tuple[str, re.Pattern[str]]]:
    shapes = [s for s, _ in Counter(format_of(v) for v in values).most_common(MAX_FORMATS)]
    return [(s.replace("-", ""), re.compile(rf"(?<![0-9A-Za-z]){_pattern(s, lookalikes)}(?![0-9A-Za-z])"))
            for s in shapes if s]


def _one_edit_away(code: str, classes: str) -> Iterator[str]:
    """Every code one substitution (same character class) or one swap of neighbours away."""
    for i, (ch, cls) in enumerate(zip(code, classes, strict=True)):
        for other in _DIGITS if cls == "9" else _LETTERS:
            if other != ch:
                yield f"{code[:i]}{other}{code[i + 1:]}"
    for i in range(len(code) - 1):
        if code[i] != code[i + 1]:
            yield f"{code[:i]}{code[i + 1]}{code[i]}{code[i + 2:]}"


class CodeIndex:
    """In-memory index of property codes and secondary identifiers (parcel numbers)."""

    def __init__(self, codes: dict[int, str], pins: dict[int, str] | None = None) -> None:
        usable = {pid: code for pid, code in codes.items() if len(canonical(code)) >= MIN_CODE_CHARS}
        pins = {pid: pin for pid, pin in (pins or {}).items() if len(canonical(pin)) >= MIN_NEAR_CHARS}
        self._by_code = {canonical(code): pid for pid, code in usable.items()}
        self._by_pin = {canonical(pin): pid for pid, pin in pins.items()}
        self._code_formats = _compile(list(usable.values()), lookalikes=True)
        self._pin_formats = _compile(list(pins.values()), lookalikes=False)

    def scan(self, value: str, location: str) -> list[CodeHit]:
        """Every code or parcel number found in ``value``, exact or one typo away."""
        hits: dict[tuple[int, CodeHitKind, str], CodeHit] = {}

        def add(pid: int, kind: CodeHitKind, raw: str) -> None:
            hits.setdefault((pid, kind, raw), CodeHit(pid, kind, location, raw))

        for _, pattern in self._pin_formats:
            for match in pattern.finditer(value):
                pid = self._by_pin.get(canonical(match.group()))
                if pid is not None:
                    add(pid, CodeHitKind.PARCEL, match.group())
        for classes, pattern in self._code_formats:
            for match in pattern.finditer(value):
                raw = canonical(match.group())
                fixed = "".join((_TO_DIGIT if cls == "9" else _TO_LETTER).get(ch, ch)
                                for ch, cls in zip(raw, classes, strict=True))
                pid = self._by_code.get(fixed)
                if pid is not None:
                    add(pid, CodeHitKind.EXACT if fixed == raw else CodeHitKind.NEAR, raw)
                elif len(fixed) >= MIN_NEAR_CHARS:
                    for neighbour in _one_edit_away(fixed, classes):
                        pid = self._by_code.get(neighbour)
                        if pid is not None:
                            add(pid, CodeHitKind.NEAR, raw)
        return list(hits.values())
