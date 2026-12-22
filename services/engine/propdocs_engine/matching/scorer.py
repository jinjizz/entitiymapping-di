"""Candidate generation (blocking), evidence extraction and explainable 0..1 scoring for one document."""

from dataclasses import dataclass, field

from propdocs_core.constants import RULES_VERSION, AddressRole
from propdocs_core.text import normalize
from propdocs_engine.matching.address_match import address_similarity
from propdocs_engine.matching.address_roles import split_by_role
from propdocs_engine.matching.blocking import SMALL_LIST, AddressIndex
from propdocs_engine.matching.code_match import CodeHit, CodeHitKind, CodeIndex, canonical

ALIAS_SCORE = 0.95
EXACT_BASE, EXACT_ADDR_WEIGHT = 0.75, 0.25
NEAR_BASE, NEAR_ADDR_WEIGHT = 0.55, 0.25
ADDRESS_ONLY_WEIGHT = 0.80
ZIP_FACTOR_MATCH, ZIP_FACTOR_MISSING, ZIP_FACTOR_MISMATCH = 1.0, 0.7, 0.4
ADDRESS_PRESENT = 0.75  # similarity from which an address counts as "this property's address is in the text"
# Fuzzy alignment is linear in text length. A long document is reduced to its opening plus the words after every
# house number the master list knows, which keeps every address and drops the boilerplate.
MAX_NORMALISED_CHARS = 6_000
WORDS_PER_WINDOW = 8


@dataclass(frozen=True)
class PropertyRef:
    id: int
    property_code: str
    street_number: str
    street_name: str
    zipcode: str
    pin: str = ""


@dataclass
class Candidate:
    property_id: int
    score: float
    reason: str
    features: dict = field(default_factory=dict)


@dataclass(frozen=True)
class DocumentInput:
    file_name: str
    folder: str
    text: str
    doc_type: str = "UNKNOWN"


@dataclass(frozen=True)
class Evidence:
    """What one document says, normalised once and compared with every candidate."""

    codes: dict[int, CodeHit]  # best code hit per property, from text that may count as evidence
    other_codes: frozenset[int]  # properties whose code appears only in another party's text
    aliases: frozenset[int]
    postcodes: frozenset[str]
    all_postcodes: frozenset[str]
    named: str  # file name, folder and subject-labelled text: says outright what the document is about
    evidence: str  # everything that may count
    other: str  # another party's details: never evidence, only a warning


class Scorer:
    """Holds the property master and alias memory; scores documents against it."""

    version = RULES_VERSION
    auto_threshold: float | None = None  # the configured threshold applies

    def __init__(self, properties: list[PropertyRef], aliases: dict[tuple[str, str], int]) -> None:
        self.properties = {p.id: p for p in properties}
        self.addresses = AddressIndex((p.id, p.street_number, p.street_name, p.zipcode) for p in properties)
        self.codes = CodeIndex({p.id: p.property_code for p in properties}, {p.id: p.pin for p in properties if p.pin})
        self.aliases = aliases

    @staticmethod
    def alias_keys(doc: DocumentInput, code_hits: list[CodeHit]) -> set[str]:
        """The names a reviewer's correction is remembered under: the cleaned file name and any mistyped code."""
        stem = doc.file_name.rsplit(".", 1)[0]
        keys = {normalize(stem, drop_noise=True)}
        keys.update(hit.raw.lower() for hit in code_hits if hit.kind == CodeHitKind.NEAR)
        return {k for k in keys if k}

    def _shorten(self, text: str) -> str:
        if len(text) <= MAX_NORMALISED_CHARS:
            return text
        words = text[MAX_NORMALISED_CHARS:].split()
        windows = [" ".join(words[i:i + WORDS_PER_WINDOW]) for i, w in enumerate(words) if w in self.addresses.numbers]
        return " ".join([text[:MAX_NORMALISED_CHARS], *windows])

    def read(self, doc: DocumentInput) -> Evidence:
        """Everything the comparisons need from a document, computed once."""
        roles = split_by_role(doc.text)
        hits = [*self.codes.scan(doc.file_name, "FILENAME"), *self.codes.scan(doc.folder, "FOLDER"),
                *self.codes.scan(roles.evidence, "TEXT")]
        best: dict[int, CodeHit] = {}
        for hit in hits:
            current = best.get(hit.property_id)
            if current is None or (current.kind == CodeHitKind.NEAR and hit.kind != CodeHitKind.NEAR):
                best[hit.property_id] = hit
        other_codes = {h.property_id for h in self.codes.scan(roles.other, "TEXT")} - set(best)
        keys = {(k, doc.doc_type) for k in self.alias_keys(doc, hits)}
        name = f"{doc.file_name} {doc.folder}"
        postcodes = self.addresses.postcodes.find(f"{name} {roles.evidence}")
        return Evidence(
            codes=best, other_codes=frozenset(other_codes),
            aliases=frozenset(self.aliases[k] for k in keys if k in self.aliases),
            postcodes=frozenset(postcodes),
            all_postcodes=frozenset(postcodes | self.addresses.postcodes.find(roles.other)),
            named=self._shorten(normalize(f"{name} {roles.subject}", drop_noise=True)),
            evidence=self._shorten(normalize(f"{name} {roles.evidence}", drop_noise=True)),
            other=self._shorten(normalize(roles.other, drop_noise=True)),
        )

    def block(self, seen: Evidence) -> set[int]:
        """The properties worth comparing with this document (see ``blocking``)."""
        words = [*seen.evidence.split(), *seen.other.split()]
        ids = set(seen.codes) | seen.other_codes | seen.aliases
        ids |= self.addresses.in_postcodes(set(seen.all_postcodes), set(words)) | self.addresses.near_numbers(words)
        if not ids and len(self.properties) <= SMALL_LIST:
            ids = set(self.properties)
        return ids

    def score(self, doc: DocumentInput, top_k: int) -> list[Candidate]:
        """The top_k blocked candidates, best first."""
        scored = self.candidates(doc)
        scored.sort(key=lambda c: (-c.score, c.property_id))
        return scored[:top_k]

    def candidates(self, doc: DocumentInput, extra_ids: set[int] | None = None) -> list[Candidate]:
        """Every blocked candidate with its features, unsorted. Cost grows with evidence, not with the list.

        ``extra_ids`` compares with exactly those properties instead (random non-match pairs for training)."""
        seen = self.read(doc)
        ids = self.block(seen) if extra_ids is None else extra_ids
        found = [self._score_one(pid, seen) for pid in ids]
        self._add_context(found, seen)
        return found

    @staticmethod
    def _add_context(found: list[Candidate], seen: Evidence) -> None:
        """Facts about the document as a whole that no single pair shows. The router acts on them."""
        subjects = {c.property_id for c in found if c.features["address_role"] == AddressRole.SUBJECT}
        other_party = bool(seen.other_codes) or any(
            c.features["address_role"] == AddressRole.OTHER_PARTY for c in found)
        for candidate in found:
            if len(subjects) > 1:
                candidate.features["subjects_named"] = len(subjects)
            elif subjects and candidate.property_id not in subjects:
                candidate.features["subject_elsewhere"] = True
            if other_party:
                candidate.features["other_party_named"] = True

    def _address(self, prop: PropertyRef, seen: Evidence) -> tuple[float, AddressRole | None]:
        """Best similarity over text that counts as evidence, and whose address it is."""
        score = address_similarity(prop.street_number, prop.street_name, seen.evidence)
        if score >= ADDRESS_PRESENT:
            named = address_similarity(prop.street_number, prop.street_name, seen.named) >= ADDRESS_PRESENT
            return score, AddressRole.SUBJECT if named else AddressRole.UNLABELLED
        if seen.other and address_similarity(prop.street_number, prop.street_name, seen.other) >= ADDRESS_PRESENT:
            return score, AddressRole.OTHER_PARTY
        return score, None

    def _score_one(self, pid: int, seen: Evidence) -> Candidate:
        prop = self.properties[pid]
        code_hit, alias_hit = seen.codes.get(pid), pid in seen.aliases
        addr, role = self._address(prop, seen)
        if not seen.postcodes or not prop.zipcode:
            zip_factor, zip_label = ZIP_FACTOR_MISSING, "ZIP_MISSING"
        elif canonical(prop.zipcode) in seen.postcodes:
            zip_factor, zip_label = ZIP_FACTOR_MATCH, "ZIP_MATCH"
        else:
            zip_factor, zip_label = ZIP_FACTOR_MISMATCH, "ZIP_MISMATCH"

        parts: list[str] = []
        if code_hit and code_hit.kind in (CodeHitKind.EXACT, CodeHitKind.PARCEL):
            score = EXACT_BASE + EXACT_ADDR_WEIGHT * addr
            parts.append(f"{code_hit.kind.value}({code_hit.location})")
        elif code_hit:
            score = NEAR_BASE + NEAR_ADDR_WEIGHT * addr
            parts.append(f"CODE_NEAR({code_hit.location}:{code_hit.raw})")
        else:
            score = ADDRESS_ONLY_WEIGHT * addr * zip_factor
        if alias_hit:
            score = max(score, ALIAS_SCORE)
            parts.insert(0, "ALIAS")
        parts.append(f"ADDR {addr:.2f}" + (f" ({role.value})" if role else ""))
        parts.append(zip_label)

        features = {
            "code": code_hit.kind.value if code_hit else None,
            "code_location": code_hit.location if code_hit else None,
            "alias": alias_hit,
            "address": addr,
            "address_role": role.value if role else None,
            "zip": zip_label,
        }
        return Candidate(pid, round(min(score, 1.0), 4), " + ".join(parts), features)
