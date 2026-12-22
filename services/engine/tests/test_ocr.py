"""Scans: read when they can be, trusted only as far as the reader trusts itself."""

import shutil
from pathlib import Path
from random import Random

import pytest

from propdocs_core.config import SETTINGS
from propdocs_engine.pdf import ocr
from propdocs_engine.pdf.extractor import ERROR_NO_TEXT_LAYER, extract_pdf
from propdocs_engine.seed.pdf_writer import write_image_only_pdf, write_pdf, write_scanned_pdf

LINES = ["Property: 4521 Rainier Ave S, Seattle, WA 98103", "Property Code: 98103-004417"]
needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract is not installed")


@needs_tesseract
def test_a_scan_is_read_with_its_confidence(tmp_path: Path) -> None:
    write_scanned_pdf(tmp_path / "scan.pdf", "INDUSTRIAL LEASE AGREEMENT", LINES, Random(1))
    result = extract_pdf(tmp_path / "scan.pdf")
    assert result.ok and "98103-004417" in result.text and "4521 Rainier" in result.text
    assert result.ocr_confidence and result.ocr_confidence > SETTINGS.OCR_MIN_CONFIDENCE


@needs_tesseract
def test_an_illegible_scan_stays_a_scan(tmp_path: Path) -> None:
    write_image_only_pdf(tmp_path / "blank.pdf")
    assert extract_pdf(tmp_path / "blank.pdf").error_code == ERROR_NO_TEXT_LAYER


def test_typed_documents_never_reach_ocr(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ocr, "read_pages", lambda *_: pytest.fail("OCR was called"))
    write_pdf(tmp_path / "typed.pdf", "LEASE", LINES)
    result = extract_pdf(tmp_path / "typed.pdf")
    assert result.ok and result.ocr_confidence is None


def test_without_ocr_a_scan_waits_for_a_person(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "OCR_ENABLED", False)
    write_scanned_pdf(tmp_path / "scan.pdf", "LEASE", LINES, Random(1))
    assert extract_pdf(tmp_path / "scan.pdf").error_code == ERROR_NO_TEXT_LAYER


def test_word_table_becomes_lines_and_paragraphs() -> None:
    header = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
    rows = ["5\t1\t1\t1\t1\t1\t0\t0\t0\t0\t96\tPremises:", "5\t1\t1\t1\t1\t2\t0\t0\t0\t0\t90\t88",
            "5\t1\t1\t1\t2\t1\t0\t0\t0\t0\t84\tCommerce", "4\t1\t2\t1\t1\t0\t0\t0\t0\t0\t-1\t",
            '5\t1\t2\t1\t1\t1\t0\t0\t0\t0\t90\t"Tenant']
    page = ocr.parse_tsv("\n".join([header, *rows]))
    assert page.text == 'Premises: 88\nCommerce\n\n"Tenant' and page.confidence == 90.0 and page.words == 4
