"""Property-code detection: exact hits and near misses (one typo, swapped digits, O/0, I/1)."""

import re
from dataclasses import dataclass

from propdocs_core.constants import CodeHitKind

# zip(5) + separator + 6 chars that may contain look-alike letters.
_CODE_LIKE = re.compile(r"(?<![0-9A-Za-z])([0-9OoIl]{5})[-_ ]?([0-9OoIl]{6})(?![0-9A-Za-z])")
_PIN_LIKE = re.compile(r"(?<![0-9])(\d{10})(?![0-9])")  # King County parcel number (Major 6 + Minor 4)
_LOOKALIKES = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1"})


@dataclass(frozen=True)
class CodeHit:
    property_id: int
    kind: CodeHitKind
    location: str  # FILENAME | FOLDER | TEXT
    raw: str


def _is_one_edit(a: str, b: str) -> bool:
    """Same length and either one substitution or one adjacent transposition."""
    if len(a) != len(b) or a == b:
        return False
    diffs = [i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]
    if len(diffs) == 1:
        return True
    if len(diffs) == 2 and diffs[1] == diffs[0] + 1:
        i, j = diffs
        return a[i] == b[j] and a[j] == b[i]
    return False


class CodeIndex:
    """In-memory index of property codes as 11-digit strings."""

    def __init__(self, codes: dict[int, str], pins: dict[int, str] | None = None) -> None:
        self._by_digits: dict[str, int] = {code.replace("-", ""): pid for pid, code in codes.items()}
        self._by_pin: dict[str, int] = {pin: pid for pid, pin in (pins or {}).items()}

    def scan(self, value: str, location: str) -> list[CodeHit]:
        hits: list[CodeHit] = [
            CodeHit(self._by_pin[pin], CodeHitKind.PARCEL, location, pin)
            for pin in _PIN_LIKE.findall(value) if pin in self._by_pin
        ]
        for zip_part, tail in _CODE_LIKE.findall(value):
            raw = f"{zip_part}{tail}"
            digits = raw.translate(_LOOKALIKES)
            exact = self._by_digits.get(digits)
            if exact is not None:
                kind = CodeHitKind.EXACT if digits == raw else CodeHitKind.NEAR
                hits.append(CodeHit(exact, kind, location, raw))
                continue
            for known, pid in self._by_digits.items():
                if _is_one_edit(digits, known):
                    hits.append(CodeHit(pid, CodeHitKind.NEAR, location, raw))
        return hits
