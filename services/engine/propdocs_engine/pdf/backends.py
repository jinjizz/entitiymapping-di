"""Text-extraction backends. Primary: PDFium (Chrome's engine, fast, permissive license).
Fallback: pypdf (pure Python, tolerant of odd structure). OCR (Tesseract/docTR/Docling) plugs in
behind the same protocol for scanned documents."""

from pathlib import Path
from typing import Protocol

import pypdfium2 as pdfium
from pypdf import PdfReader


class ExtractionBackend(Protocol):
    name: str

    def extract(self, path: Path, max_pages: int) -> tuple[str, int]:
        """Return (text, page_count). Raise on unreadable input."""
        ...


class PdfiumBackend:
    name = "PDFIUM"

    def extract(self, path: Path, max_pages: int) -> tuple[str, int]:
        document = pdfium.PdfDocument(str(path))
        try:
            page_count = len(document)
            parts: list[str] = []
            for index in range(min(page_count, max_pages)):
                page = document[index]
                text_page = page.get_textpage()
                parts.append(text_page.get_text_bounded() or "")
                text_page.close()
                page.close()
            return "\n".join(parts), page_count
        finally:
            document.close()


class PypdfBackend:
    name = "PYPDF"

    def extract(self, path: Path, max_pages: int) -> tuple[str, int]:
        reader = PdfReader(path)
        page_count = len(reader.pages)
        parts = [(reader.pages[i].extract_text() or "") for i in range(min(page_count, max_pages))]
        return "\n".join(parts), page_count


DEFAULT_BACKENDS: tuple[ExtractionBackend, ...] = (PdfiumBackend(), PypdfBackend())
