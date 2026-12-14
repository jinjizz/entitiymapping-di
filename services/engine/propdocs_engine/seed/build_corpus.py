"""Generate the messy multi-source document corpus and its hidden ground truth."""

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from random import Random

from propdocs_core.constants import EXCLUSIVE_DOC_TYPES, PUBLIC_DOC_TYPES, DocType
from propdocs_engine.seed.hard_cases import add_cross_source_duplicates, add_extensionless, add_unreadable
from propdocs_engine.seed.load_properties import SeedProperty
from propdocs_engine.seed.messify import (
    MESSY_FOLDERS,
    apply_typos,
    corrupt_code,
    long_form_address,
    mangled_label,
    pick_pattern,
)
from propdocs_engine.seed.pdf_writer import TITLES, write_corrupt_pdf, write_pdf

SHAREPOINT_DIR = "SharePoint - Leasing and Legal"
GDRIVE_DIR = "Google Drive - Marketing"
BUCKET_COUNTS: dict[str, int] = {
    "CLEAN_CODE": 98, "FUZZY_ONLY": 60, "CORRUPTED_CODE": 40, "MISFILED": 10, "STREET_ONLY": 6, "NOISE": 35,
}
CONFLICT_PROPERTIES = 2
# Public-record documents carry the county parcel number even when no internal code is present.
PARCEL_DOC_TYPES = frozenset({DocType.TAX_BILL, DocType.TITLE_REPORT, DocType.SURVEY})
NOISE_TITLES = ("VENDOR INVOICE", "MEETING NOTES", "INSURANCE CERTIFICATE - CORPORATE", "IT ASSET REGISTER")
DOC_TYPE_POOL = [t for t in DocType if t != DocType.UNKNOWN]


@dataclass
class TruthRow:
    source_dir: str
    rel_path: str
    true_property_id: int | None
    bucket: str
    doc_type: str


class CorpusBuilder:
    def __init__(self, root: Path, properties: list[SeedProperty], property_ids: list[int], seed: int) -> None:
        self.root = root
        self.rng = Random(seed + 1)
        self.props = dict(zip(property_ids, properties, strict=True))
        self.truth: list[TruthRow] = []
        self.used_names: set[str] = set()
        self.exclusive_used: set[tuple[int, DocType]] = set()
        ids = list(property_ids)
        self.rng.shuffle(ids)
        self.demo_property_id = ids[0]
        self.conflict_ids = ids[1 : 1 + CONFLICT_PROPERTIES]
        self.pool = ids[1 + CONFLICT_PROPERTIES :]

    # -- helpers -----------------------------------------------------------------------------
    @staticmethod
    def source_for(doc_type: DocType | None) -> str:
        return GDRIVE_DIR if doc_type in PUBLIC_DOC_TYPES else SHAREPOINT_DIR

    def pick_type(self, pid: int) -> DocType:
        while True:
            doc_type = self.rng.choice(DOC_TYPE_POOL)
            if doc_type not in EXCLUSIVE_DOC_TYPES or (pid, doc_type) not in self.exclusive_used:
                if doc_type in EXCLUSIVE_DOC_TYPES:
                    self.exclusive_used.add((pid, doc_type))
                return doc_type

    def place(self, source_dir: str, file_name: str, code: str | None, force_folder: str | None = None) -> Path:
        folder = force_folder or (code if code and self.rng.random() < 0.25 else self.rng.choice(MESSY_FOLDERS))
        rel = Path(folder) / file_name
        while f"{source_dir}/{rel.as_posix()}" in self.used_names:
            rel = Path(folder) / f"{rel.stem} (1){rel.suffix}"
        self.used_names.add(f"{source_dir}/{rel.as_posix()}")
        return rel

    def emit(self, pid: int | None, bucket: str, doc_type: DocType | None, name: str, title: str,
             lines: list[str], folder_code: str | None = None, force_folder: str | None = None) -> None:
        source_dir = self.source_for(doc_type)
        rel = self.place(source_dir, apply_typos(self.rng, name), folder_code, force_folder)
        write_pdf(self.root / source_dir / rel, title, lines)
        self.truth.append(TruthRow(source_dir, rel.as_posix(), pid, bucket, doc_type.value if doc_type else "NOISE"))

    # -- buckets -----------------------------------------------------------------------------
    def clean(self, pid: int, doc_type: DocType) -> None:
        p = self.props[pid]
        name = pick_pattern(self.rng, doc_type, with_code=True).format(code=p.property_code, zip=p.zipcode, label="")
        lines = [f"Property: {p.street_number} {p.street_name}, {p.city}, WA {p.zipcode}",
                 f"Property Code: {p.property_code}", f"Building area: {p.building_sqft} SF",
                 "Prepared for asset management."]
        self.emit(pid, "CLEAN_CODE", doc_type, name, TITLES[doc_type], lines, folder_code=p.property_code)

    def fuzzy(self, pid: int, doc_type: DocType) -> None:
        p = self.props[pid]
        label = mangled_label(self.rng, p.street_number, p.street_name)
        name = pick_pattern(self.rng, doc_type, with_code=False).format(code="", zip=p.zipcode, label=label)
        lines = [f"Premises: {label}, {p.city} WA {p.zipcode}", "Reference: see leasing file.", "Prepared by broker."]
        if doc_type in PARCEL_DOC_TYPES:
            lines.append(f"Parcel No. {p.pin}")
        self.emit(pid, "FUZZY_ONLY", doc_type, name, TITLES[doc_type], lines)

    def corrupted(self, pid: int, doc_type: DocType) -> None:
        p = self.props[pid]
        bad = corrupt_code(self.rng, p.property_code)
        name = pick_pattern(self.rng, doc_type, with_code=True).format(code=bad, zip=p.zipcode, label="")
        lines = [f"Site: {long_form_address(p.street_number, p.street_name)}, {p.city}, Washington",
                 f"Ref no. {bad}", "Scanned copy."]
        self.emit(pid, "CORRUPTED_CODE", doc_type, name, TITLES[doc_type], lines)

    def _lease(self, pid: int, bucket: str, tenant: str, start: str, rent: str, extra: str = "") -> None:
        p = self.props[pid]
        lines = [f"Property: {p.street_number} {p.street_name}, {p.city}, WA {p.zipcode}",
                 f"Property Code: {p.property_code}", f"Tenant: {tenant}", f"Commencement: {start}",
                 f"Base rent: ${rent} per SF per month, NNN", extra]
        name = f"{p.property_code} lease {tenant.split()[0]}.pdf"
        self.emit(pid, bucket, DocType.LEASE, name, TITLES[DocType.LEASE], [ln for ln in lines if ln])
        self.exclusive_used.add((pid, DocType.LEASE))

    def conflicts(self) -> None:
        """One true conflict (two live leases, same start) and one succession (newer lease supersedes)."""
        succession, conflict = self.conflict_ids
        self._lease(succession, "SUCCESSION", "Cascade Logistics LLC", "2019-01-01", "0.74")
        self._lease(succession, "SUCCESSION", "Northline Freight Inc", "2024-02-01", "1.05",
                    "This lease supersedes the prior lease dated 2019-01-01.")
        self._lease(conflict, "CONFLICT", "Cascade Logistics LLC", "2023-07-15", "0.92")
        self._lease(conflict, "CONFLICT", "Summit Cold Storage Co", "2023-07-15", "0.98")

    def misfiled(self, pid: int, doc_type: DocType) -> None:
        """Saved under ANOTHER property's code folder: folder evidence points the wrong way."""
        p = self.props[pid]
        wrong = self.props[self.rng.choice([i for i in self.pool if i != pid])]
        label = mangled_label(self.rng, p.street_number, p.street_name)
        name = pick_pattern(self.rng, doc_type, with_code=False).format(code="", zip=p.zipcode, label=label)
        lines = [f"Premises: {label}, {p.city} WA {p.zipcode}", "Filed by leasing assistant."]
        self.emit(pid, "MISFILED", doc_type, name, TITLES[doc_type], lines, force_folder=wrong.property_code)

    def street_only(self, pid: int, doc_type: DocType) -> None:
        """No house number, no code: only street + zip. Weak evidence by design."""
        p = self.props[pid]
        name = pick_pattern(self.rng, doc_type, with_code=False).format(code="", zip=p.zipcode, label=p.street_name)
        lines = [f"Location: {p.street_name}, {p.city} WA {p.zipcode}"]
        self.emit(pid, "STREET_ONLY", doc_type, name, TITLES[doc_type], lines)

    def noise(self, index: int) -> None:
        title = self.rng.choice(NOISE_TITLES)
        name = f"{title.split()[0].title()} {index:03d} {self.rng.choice(('scan', 'final', 'misc'))}.pdf"
        lines = ["Billing address: 1200 Corporate Plaza, Dallas, TX 75201",
                     f"Reference {self.rng.randint(10000, 99999)}"]
        self.emit(None, "NOISE", None, name, title, lines)

    def demo(self) -> None:
        p = self.props[self.demo_property_id]
        label = f"{p.street_number} {long_form_address('', p.street_name).strip()}"
        lines = [f"Premises: {label}, {p.city} WA {p.zipcode}", "Class A distribution space available.",
                     "Contact leasing team."]
        self.emit(self.demo_property_id, "FUZZY_ONLY", DocType.BROCHURE, f"{label} Brochure FINAL.pdf",
                  TITLES[DocType.BROCHURE], lines)

    def build(self) -> list[TruthRow]:
        self.demo()
        self.conflicts()
        makers = {"CLEAN_CODE": self.clean, "FUZZY_ONLY": self.fuzzy, "CORRUPTED_CODE": self.corrupted,
                  "MISFILED": self.misfiled, "STREET_ONLY": self.street_only}
        for bucket, count in BUCKET_COUNTS.items():
            for i in range(count - (1 if bucket == "FUZZY_ONLY" else 0)):
                if bucket == "NOISE":
                    self.noise(i)
                    continue
                pid = self.rng.choice(self.pool)
                makers[bucket](pid, self.pick_type(pid))
        add_unreadable(self)
        add_extensionless(self)
        add_cross_source_duplicates(self)
        corrupt_rel = Path("TO SORT") / "Q4 lease export.pdf"
        write_corrupt_pdf(self.root / SHAREPOINT_DIR / corrupt_rel)
        self.truth.append(TruthRow(SHAREPOINT_DIR, corrupt_rel.as_posix(), None, "CORRUPT_FILE", "UNKNOWN"))
        return self.truth


def write_truth(rows: list[TruthRow], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["source_dir", "rel_path", "true_property_id", "bucket", "doc_type"])
        for r in rows:
            writer.writerow([r.source_dir, r.rel_path, r.true_property_id or "", r.bucket, r.doc_type])


def write_demo_state(path: Path, builder: CorpusBuilder) -> None:
    path.write_text(json.dumps({"DEMO_PROPERTY_ID": builder.demo_property_id,
                                "CONFLICT_PROPERTY_IDS": builder.conflict_ids}, indent=2), "utf-8")
