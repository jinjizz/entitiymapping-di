"""PDF extraction orchestrator: tries backends in order and never raises.
Every failure becomes an error code the review UI can show."""

import logging
from dataclasses import dataclass
from pathlib import Path

from propdocs_core.config import SETTINGS
from propdocs_engine.pdf import ocr
from propdocs_engine.pdf.backends import DEFAULT_BACKENDS, ExtractionBackend

LOG = logging.getLogger(__name__)
logging.getLogger("pypdf").setLevel(logging.ERROR)

ERROR_UNREADABLE = "PDF_UNREADABLE"
ERROR_NO_TEXT_LAYER = "NO_TEXT_LAYER"  # a scan that OCR could not read, or OCR is off
ERROR_MISSING = "FILE_MISSING"
PDF_MAGIC = b"%PDF-"
MIN_PAGE_CHARS = 20  # a page with less text than this is treated as an image
MIN_OCR_WORDS = 5  # fewer words than this is noise, not a document


@dataclass(frozen=True)
class ExtractResult:
    text: str
    page_count: int
    error_code: str | None
    backend: str | None = None
    ocr_confidence: float | None = None  # 0..100 when most of the text came from OCR, else None

    @property
    def ok(self) -> bool:
        return self.error_code is None


def _looks_like_pdf(path: Path) -> bool:
    with path.open("rb") as handle:
        return PDF_MAGIC in handle.read(1024)


def _with_ocr(path: Path, pages: list[str], page_count: int, backend: str) -> ExtractResult:
    """Fill in pages that have no text layer: a whole scan, or a signed page scanned into a typed document."""
    blank = [i for i, page in enumerate(pages) if len(page.strip()) < MIN_PAGE_CHARS]
    read = ocr.read_pages(path, blank) if blank else {}
    read = {i: page for i, page in read.items() if page.words >= MIN_OCR_WORDS}
    typed = sum(len(page) for i, page in enumerate(pages) if i not in read)
    scanned = sum(len(page.text) for page in read.values())
    text = "\n".join(read[i].text if i in read else page for i, page in enumerate(pages)).strip()
    if not text:
        return ExtractResult("", page_count, ERROR_NO_TEXT_LAYER, backend)
    confidence = None
    if scanned > typed:
        words = sum(page.words for page in read.values())
        confidence = round(sum(page.confidence * page.words for page in read.values()) / words, 1)
    return ExtractResult(text, page_count, None, f"{backend}+OCR" if read else backend, confidence)


def extract_pdf(
    path: Path,
    max_pages: int = SETTINGS.MAX_PDF_PAGES,
    backends: tuple[ExtractionBackend, ...] = DEFAULT_BACKENDS,
) -> ExtractResult:
    if not path.exists():
        return ExtractResult("", 0, ERROR_MISSING)
    if not _looks_like_pdf(path):
        return ExtractResult("", 0, f"{ERROR_UNREADABLE}:NOT_A_PDF")

    last_error = "UNKNOWN"
    for backend in backends:
        try:
            pages, page_count = backend.extract(path, max_pages)
        except Exception as exc:  # backends raise many types on malformed bytes
            last_error = type(exc).__name__
            LOG.warning("%s failed on %s: %s", backend.name, path.name, exc)
            continue
        return _with_ocr(path, pages, page_count, backend.name)
    return ExtractResult("", 0, f"{ERROR_UNREADABLE}:{last_error}")
