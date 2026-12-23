"""Read scanned pages with Tesseract: open source, runs on a CPU, over 100 languages, nothing leaves the network.

Tesseract is called as a program, so the engine still starts (and says so) where it is not installed. To use another
reader (PaddleOCR, Docling, a cloud API), write one class with ``read_page`` and return it from ``get_ocr``.

Every word comes back with a confidence. The average travels with the document: text the reader was unsure of can
suggest a property, but it cannot file a document on its own.
"""

import csv
import io
import logging
import os
import shutil
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import pypdfium2 as pdfium
from PIL import Image

from propdocs_core.config import SETTINGS

LOG = logging.getLogger(__name__)
PAGE_TIMEOUT_SECONDS = 60
POINTS_PER_INCH = 72
# Tesseract's own threads fight each other on small pages; more engine workers is the better way to use more cores.
ONE_THREAD = {**os.environ, "OMP_THREAD_LIMIT": "1"}
MAX_PIXELS = 40_000_000  # a mis-sized page must not exhaust memory


@dataclass(frozen=True)
class OcrPage:
    """Text of one page and the reader's average word confidence, 0..100."""

    text: str
    confidence: float
    words: int


class OcrEngine(Protocol):
    name: str

    def read_page(self, image: Image.Image) -> OcrPage: ...


class TesseractEngine:
    """Runs the ``tesseract`` program on one page image at a time."""

    name = "TESSERACT"

    def __init__(self, binary: str, languages: str) -> None:
        self.binary, self.languages = binary, languages

    def read_page(self, image: Image.Image) -> OcrPage:
        """Raises ``subprocess`` errors on failure; the caller treats the page as unreadable."""
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        done = subprocess.run(  # noqa: S603  (fixed program and arguments; the page goes in on stdin)
            [self.binary, "stdin", "stdout", "-l", self.languages, "--dpi", str(SETTINGS.OCR_DPI), "tsv"],
            input=buffer.getvalue(), capture_output=True, timeout=PAGE_TIMEOUT_SECONDS, check=True, env=ONE_THREAD)
        return parse_tsv(done.stdout.decode("utf-8", "replace"))


def parse_tsv(tsv: str) -> OcrPage:
    """Rebuild lines and paragraphs from Tesseract's word table. Line breaks matter: they end an address."""
    lines: dict[tuple[str, str, str], list[str]] = {}
    scores: list[float] = []
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        word, confidence = (row.get("text") or "").strip(), float(row.get("conf") or -1)
        if not word or confidence < 0:
            continue
        lines.setdefault((row["block_num"], row["par_num"], row["line_num"]), []).append(word)
        scores.append(confidence)
    out: list[str] = []
    previous: tuple[str, str] | None = None
    for (block, paragraph, _), words in lines.items():
        if previous not in (None, (block, paragraph)):
            out.append("")
        out.append(" ".join(words))
        previous = (block, paragraph)
    return OcrPage("\n".join(out), round(sum(scores) / len(scores), 1) if scores else 0.0, len(scores))


@lru_cache(maxsize=4)
def _tesseract(languages: str) -> TesseractEngine | None:
    binary = shutil.which("tesseract")
    if binary is None:
        LOG.warning("OCR is on but tesseract is not installed: scanned documents will wait for a person")
        return None
    return TesseractEngine(binary, languages)


@lru_cache(maxsize=1)
def installed_languages() -> tuple[str, ...]:
    """The languages this machine can read, as Tesseract codes. Empty when it is not installed."""
    binary = shutil.which("tesseract")
    if binary is None:
        return ()
    listed = subprocess.run([binary, "--list-langs"], capture_output=True, text=True, timeout=20, check=False)
    # The first line is a heading; "osd" detects orientation and is not a language.
    return tuple(line.strip() for line in listed.stdout.splitlines()[1:] if line.strip() and line.strip() != "osd")


def get_ocr() -> OcrEngine | None:
    """The configured reader, or None when OCR is switched off or not installed."""
    return _tesseract(SETTINGS.OCR_LANGUAGES) if SETTINGS.OCR_ENABLED else None


def read_pages(path: Path, indexes: list[int]) -> dict[int, OcrPage]:
    """OCR these pages of a PDF. A page that fails is left out rather than failing the document."""
    engine = get_ocr()
    if engine is None:
        return {}
    pages: dict[int, OcrPage] = {}
    document = pdfium.PdfDocument(str(path))
    try:
        for index in indexes[: SETTINGS.OCR_MAX_PAGES]:
            page = document[index]
            width, height = page.get_size()
            scale = SETTINGS.OCR_DPI / POINTS_PER_INCH
            scale = min(scale, (MAX_PIXELS / max(width * height, 1)) ** 0.5)
            try:
                pages[index] = engine.read_page(page.render(scale=scale, grayscale=True).to_pil())
            except (subprocess.SubprocessError, OSError, ValueError) as exc:
                LOG.warning("%s could not read page %s of %s: %s", engine.name, index + 1, path.name, exc)
            finally:
                page.close()
    finally:
        document.close()
    return pages
