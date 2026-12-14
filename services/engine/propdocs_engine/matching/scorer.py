"""Candidate generation (blocking) and explainable 0..1 scoring for one document."""

from dataclasses import dataclass, field

from propdocs_core.text import find_zipcodes, normalize
from propdocs_engine.matching.address_match import address_similarity
from propdocs_engine.matching.code_match import CodeHit, CodeHitKind, CodeIndex

ALIAS_SCORE = 0.95
EXACT_BASE, EXACT_ADDR_WEIGHT = 0.75, 0.25
NEAR_BASE, NEAR_ADDR_WEIGHT = 0.55, 0.25
ADDRESS_ONLY_WEIGHT = 0.80
ZIP_FACTOR_MATCH, ZIP_FACTOR_MISSING, ZIP_FACTOR_MISMATCH = 1.0, 0.7, 0.4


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


class Scorer:
    """Holds the property master and alias memory; scores documents against it."""

    def __init__(self, properties: list[PropertyRef], aliases: dict[tuple[str, str], int]) -> None:
        self.properties = {p.id: p for p in properties}
        self.by_zip: dict[str, list[int]] = {}
        for p in properties:
            self.by_zip.setdefault(p.zipcode, []).append(p.id)
        self.codes = CodeIndex({p.id: p.property_code for p in properties}, {p.id: p.pin for p in properties if p.pin})
        self.aliases = aliases

    @staticmethod
    def alias_keys(doc: DocumentInput, code_hits: list[CodeHit]) -> set[str]:
        stem = doc.file_name.rsplit(".", 1)[0]
        keys = {normalize(stem, drop_noise=True)}
        keys.update(hit.raw.lower() for hit in code_hits if hit.kind == CodeHitKind.NEAR)
        return {k for k in keys if k}

    def _code_hits(self, doc: DocumentInput) -> list[CodeHit]:
        return [
            *self.codes.scan(doc.file_name, "FILENAME"),
            *self.codes.scan(doc.folder, "FOLDER"),
            *self.codes.scan(doc.text, "TEXT"),
        ]

    version = "rules-v1"
    auto_threshold: float | None = None  # the configured threshold applies

    def score(self, doc: DocumentInput, top_k: int) -> list[Candidate]:
        """The top_k blocked candidates, best first."""
        scored = self.candidates(doc)
        scored.sort(key=lambda c: c.score, reverse=True)
        return scored[:top_k]

    def candidates(self, doc: DocumentInput, extra_ids: set[int] | None = None) -> list[Candidate]:
        """Every blocked candidate with its features, unsorted. Blocking keeps a document to the properties
        its code hits, aliases or postcodes point at, so cost grows with evidence, not with the catalogue.
        ``extra_ids`` adds arbitrary properties (random non-match pairs for training)."""
        code_hits = self._code_hits(doc)
        best_code: dict[int, CodeHit] = {}
        for hit in code_hits:
            current = best_code.get(hit.property_id)
            if current is None or (current.kind == CodeHitKind.NEAR and hit.kind != CodeHitKind.NEAR):
                best_code[hit.property_id] = hit

        keys = {(k, doc.doc_type) for k in self.alias_keys(doc, code_hits)}
        alias_hits = {self.aliases[k] for k in keys if k in self.aliases}
        combined = f"{doc.file_name} {doc.folder} {doc.text}"
        zips = find_zipcodes(combined)

        candidate_ids: set[int] = set(best_code) | alias_hits
        for z in zips:
            candidate_ids.update(self.by_zip.get(z, []))
        if not candidate_ids and extra_ids is None:
            candidate_ids = set(self.properties)
        if extra_ids is not None:
            candidate_ids = set(extra_ids)

        text_norm = normalize(combined, drop_noise=True)
        return [self._score_one(pid, best_code.get(pid), pid in alias_hits, zips, text_norm) for pid in candidate_ids]

    def _score_one(
        self, pid: int, code_hit: CodeHit | None, alias_hit: bool, zips: set[str], text_norm: str
    ) -> Candidate:
        prop = self.properties[pid]
        addr = address_similarity(prop.street_number, prop.street_name, text_norm)
        if not zips:
            zip_factor, zip_label = ZIP_FACTOR_MISSING, "ZIP_MISSING"
        elif prop.zipcode in zips:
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
        parts.append(f"ADDR {addr:.2f}")
        parts.append(zip_label)

        features = {
            "code": code_hit.kind.value if code_hit else None,
            "code_location": code_hit.location if code_hit else None,
            "alias": alias_hit,
            "address": addr,
            "zip": zip_label,
        }
        return Candidate(pid, round(min(score, 1.0), 4), " + ".join(parts), features)
