"""Blocking: which properties are worth comparing with a document at all.

Comparing everything with everything costs documents x properties. Each rule here is a dictionary lookup that
answers "which properties share this evidence?", and a document's candidates are the union of the rules, so one
missing or mistyped signal does not lose the true match:

1. a property code or parcel number, exact or one edit away (``code_match``);
2. an alias a reviewer confirmed;
3. a house number together with a word of its street;
4. a postcode, narrowed by street word and house number when many properties share it.
"""

import os
import re
from collections import defaultdict
from collections.abc import Iterable

from propdocs_core.text import normalize
from propdocs_engine.matching.code_match import canonical, format_of

CROWDED_POSTCODE = 200  # properties; above this a postcode alone is not specific enough
SMALL_LIST = 5_000  # with no evidence at all, a small list is simply scanned
STREET_WORDS_AFTER_NUMBER = 4
MIN_SHARED_PREFIX = 2


class PostcodeIndex:
    """Finds postcodes in text, in whatever format the master list uses."""

    def __init__(self, postcodes: Iterable[str]) -> None:
        known = {canonical(p) for p in postcodes if p and p.strip()}
        raw = {p.strip() for p in postcodes if p and p.strip()}
        self.known = known
        prefix = os.path.commonprefix(sorted(known)) if known else ""
        # A regional list ("98xxx") lets an unknown postcode count as a mismatch. A national one cannot: any
        # five-digit number would look like a postcode, so only known ones are read.
        self.regional = len(prefix) >= MIN_SHARED_PREFIX and len(known) > 1
        self._prefix = prefix
        self._patterns = []
        for shape in sorted({format_of(p) for p in raw}):
            body = "".join({"9": "[0-9]", "A": "[A-Za-z]", "-": "[- ]?"}[ch] for ch in shape)
            self._patterns.append(re.compile(rf"(?<![0-9A-Za-z]){body}(?![0-9A-Za-z])"))

    def find(self, text: str) -> set[str]:
        """Canonical postcodes in the text."""
        found = {canonical(m.group()) for pattern in self._patterns for m in pattern.finditer(text)}
        return {p for p in found if p in self.known or (self.regional and p.startswith(self._prefix))}


class AddressIndex:
    """Properties by postcode, by house number, and by (house number, street word)."""

    def __init__(self, rows: Iterable[tuple[int, str, str, str]]) -> None:
        """``rows`` are (id, street number, street name, postcode)."""
        self.by_postcode: dict[str, list[int]] = defaultdict(list)
        self.by_number_and_word: dict[tuple[str, str], list[int]] = defaultdict(list)
        self.numbers: set[str] = set()
        self._keys: dict[int, tuple[str, frozenset[str]]] = {}
        rows = list(rows)
        for pid, number, street, postcode in rows:
            number_norm, words = normalize(number), frozenset(normalize(street).split())
            self._keys[pid] = (number_norm, words)
            if postcode:
                self.by_postcode[canonical(postcode)].append(pid)
            if number_norm:
                self.numbers.add(number_norm)
                for word in words:
                    self.by_number_and_word[(number_norm, word)].append(pid)
        self.postcodes = PostcodeIndex([postcode for *_, postcode in rows])

    def in_postcodes(self, postcodes: set[str], tokens: set[str]) -> set[int]:
        found: set[int] = set()
        for postcode in postcodes:
            block = self.by_postcode.get(postcode, [])
            if len(block) > CROWDED_POSTCODE:
                named = [p for p in block if self._is_named(p, tokens)]
                block = [p for p in named if self._keys[p][0] in tokens] or named[:CROWDED_POSTCODE]
            found.update(block)
        return found

    def _is_named(self, pid: int, tokens: set[str]) -> bool:
        """A street word that is not a bare suffix or direction ("st", "ne") appears in the document."""
        return any(len(word) > 3 and word in tokens for word in self._keys[pid][1])

    def near_numbers(self, words: list[str]) -> set[int]:
        """Properties whose house number is followed, within a few words, by a word of their street."""
        found: set[int] = set()
        for i, word in enumerate(words):
            if word in self.numbers:
                for street_word in words[i + 1:i + 1 + STREET_WORDS_AFTER_NUMBER]:
                    found.update(self.by_number_and_word.get((word, street_word), ()))
        return found
