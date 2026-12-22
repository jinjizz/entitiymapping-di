"""Shared-drive reality the clean buckets miss: scans without text, truncated uploads, error pages
saved as .pdf, files with no extension, and the same file copied into a second source."""

import shutil
from pathlib import Path
from random import Random

from propdocs_core.constants import DocType
from propdocs_engine.seed.messify import pick_pattern
from propdocs_engine.seed.pdf_writer import (
    TITLES,
    write_corrupt_pdf,
    write_image_only_pdf,
    write_pdf,
    write_scanned_pdf,
    write_truncated_pdf,
)

IMAGE_ONLY_SCANS = 14
ILLEGIBLE_EVERY = 4  # one scan in four cannot be read even by OCR
TRUNCATED_UPLOADS = 10
HTML_ERROR_PAGES = 5
EXTENSIONLESS = 5
CROSS_SOURCE_DUPLICATES = 12
SCAN_TYPES = (DocType.LEASE, DocType.TAX_BILL, DocType.INSPECTION_REPORT, DocType.ESTOPPEL, DocType.SURVEY)
DUPLICATE_BUCKETS = frozenset({"FUZZY_ONLY", "CORRUPTED_CODE"})


def add_unreadable(builder) -> None:  # noqa: ANN001  (CorpusBuilder; avoids a circular import)
    from propdocs_engine.seed.build_corpus import SHAREPOINT_DIR, TruthRow

    rng = builder.rng
    for i in range(IMAGE_ONLY_SCANS):
        pid = rng.choice(builder.pool)
        p = builder.props[pid]
        doc_type = SCAN_TYPES[i % len(SCAN_TYPES)]
        name = pick_pattern(rng, doc_type, with_code=True).format(code=p.property_code, zip=p.zipcode, label="")
        rel = builder.place(SHAREPOINT_DIR, name, None, force_folder="2023 scans")
        target = builder.root / SHAREPOINT_DIR / rel
        if i % ILLEGIBLE_EVERY == ILLEGIBLE_EVERY - 1:
            write_image_only_pdf(target)
        else:
            write_scanned_pdf(target, TITLES[doc_type], [
                f"Property: {p.street_number} {p.street_name}, {p.city}, WA {p.zipcode}",
                f"Property Code: {p.property_code}", "Signed copy, scanned for the file."], Random(f"{pid}-{i}"))
        builder.truth.append(TruthRow(SHAREPOINT_DIR, rel.as_posix(), pid, "IMAGE_ONLY_SCAN", doc_type.value))
    for i in range(TRUNCATED_UPLOADS):
        pid = rng.choice(builder.pool)
        p = builder.props[pid]
        rel = builder.place(SHAREPOINT_DIR, f"{p.property_code} upload {i:02d}.pdf", None, force_folder="TO SORT")
        lines = [f"Property: {p.street_number} {p.street_name}, {p.city}, WA {p.zipcode}"]
        write_truncated_pdf(builder.root / SHAREPOINT_DIR / rel, TITLES[DocType.RENT_ROLL], lines)
        builder.truth.append(TruthRow(SHAREPOINT_DIR, rel.as_posix(), pid, "TRUNCATED", DocType.RENT_ROLL.value))
    for i in range(HTML_ERROR_PAGES):
        rel = builder.place(SHAREPOINT_DIR, f"export {i:02d}.pdf", None, force_folder="TO SORT")
        write_corrupt_pdf(builder.root / SHAREPOINT_DIR / rel)
        builder.truth.append(TruthRow(SHAREPOINT_DIR, rel.as_posix(), None, "CORRUPT_FILE", "UNKNOWN"))


def add_extensionless(builder) -> None:  # noqa: ANN001
    from propdocs_engine.seed.build_corpus import GDRIVE_DIR, TruthRow

    for _ in range(EXTENSIONLESS):
        pid = builder.rng.choice(builder.pool)
        p = builder.props[pid]
        rel = builder.place(GDRIVE_DIR, f"{p.property_code} flyer", None, force_folder="misc")
        lines = [f"Property: {p.street_number} {p.street_name}, {p.city}, WA {p.zipcode}",
                 f"Property Code: {p.property_code}"]
        write_pdf(builder.root / GDRIVE_DIR / rel, TITLES[DocType.FLYER], lines)
        builder.truth.append(TruthRow(GDRIVE_DIR, rel.as_posix(), pid, "NO_EXTENSION", DocType.FLYER.value))


def add_cross_source_duplicates(builder) -> None:  # noqa: ANN001
    """Byte-identical copies of review-band files dropped into the other source's 'Downloads copy'."""
    from propdocs_engine.seed.build_corpus import GDRIVE_DIR, SHAREPOINT_DIR, TruthRow

    originals = [r for r in builder.truth if r.bucket in DUPLICATE_BUCKETS]
    for row in builder.rng.sample(originals, CROSS_SOURCE_DUPLICATES):
        target_dir = GDRIVE_DIR if row.source_dir == SHAREPOINT_DIR else SHAREPOINT_DIR
        rel = builder.place(target_dir, Path(row.rel_path).name, None, force_folder="Downloads copy")
        target = builder.root / target_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(builder.root / row.source_dir / row.rel_path, target)
        builder.truth.append(TruthRow(target_dir, rel.as_posix(), row.true_property_id, "DUPLICATE", row.doc_type))
