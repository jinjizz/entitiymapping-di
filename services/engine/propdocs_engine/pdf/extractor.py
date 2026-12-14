"""PDF extraction orchestrator: tries backends in order and never raises.
Every failure becomes an error code the review UI can show."""

import logging
from dataclasses import dataclass
from pathlib import Path

from propdocs_core.config import SETTINGS
from propdocs_engine.pdf.backends import DEFAULT_BACKENDS, ExtractionBackend

LOG = logging.getLogger(__name__)
logging.getLogger("pypdf").setLevel(logging.ERROR)

ERROR_UNREADABLE = "PDF_UNREADABLE"
ERROR_NO_TEXT_LAYER = "NO_TEXT_LAYER"  # likely a scan: routed to the OCR stage when enabled
ERROR_MISSING = "FILE_MISSING"
PDF_MAGIC = b"%PDF-"


@dataclass(frozen=True)
class ExtractResult:
    text: str
    page_count: int
    error_code: str | None
    backend: str | None = None

    @property
    def ok(self) -> bool:
        return self.error_code is None


def _looks_like_pdf(path: Path) -> bool:
    with path.open("rb") as handle:
        return PDF_MAGIC in handle.read(1024)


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
            text, page_count = backend.extract(path, max_pages)
        except Exception as exc:  # backends raise many types on malformed bytes
            last_error = type(exc).__name__
            LOG.warning("%s failed on %s: %s", backend.name, path.name, exc)
            continue
        text = text.strip()
        if text:
            return ExtractResult(text, page_count, None, backend.name)
        return ExtractResult("", page_count, ERROR_NO_TEXT_LAYER, backend.name)
    return ExtractResult("", 0, f"{ERROR_UNREADABLE}:{last_error}")
