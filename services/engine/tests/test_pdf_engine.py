from pathlib import Path

from propdocs_core.constants import DocType
from propdocs_engine.pdf import classify_doc_type, extract_pdf
from propdocs_engine.pdf.signals import commencement_date, is_amendment
from propdocs_engine.seed.pdf_writer import write_corrupt_pdf, write_pdf


def test_extracts_text_from_real_pdf(tmp_path: Path) -> None:
    path = tmp_path / "doc.pdf"
    write_pdf(path, "MARKETING BROCHURE", ["Property: 4521 Rainier Ave S, Seattle, WA 98103"])
    result = extract_pdf(path)
    assert result.ok and result.page_count == 1 and "Rainier" in result.text
    assert result.backend == "PDFIUM"


def test_corrupt_pdf_becomes_error_code_not_exception(tmp_path: Path) -> None:
    path = tmp_path / "broken.pdf"
    write_corrupt_pdf(path)
    result = extract_pdf(path)
    assert not result.ok and result.error_code.startswith("PDF_UNREADABLE")


def test_missing_file(tmp_path: Path) -> None:
    assert extract_pdf(tmp_path / "nope.pdf").error_code == "FILE_MISSING"


def test_doc_type_classifier_tolerates_typos() -> None:
    assert classify_doc_type("98103 leas agreement.pdf", "") == DocType.LEASE
    assert classify_doc_type("x.pdf", "PROPERTY TAX RECEIPT\nAmount due") == DocType.TAX_BILL
    assert classify_doc_type("Brochre FINAL.pdf", "") == DocType.BROCHURE


def test_lease_signals() -> None:
    text = "Tenant: Northline\nCommencement: 2024-02-01\nThis lease supersedes the prior lease."
    assert commencement_date(text).isoformat() == "2024-02-01"
    assert is_amendment(text)
