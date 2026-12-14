"""Write small but real PDFs (text layer included) plus one deliberately corrupt file."""

from pathlib import Path

from fpdf import FPDF

from propdocs_core.constants import DocType

TITLES: dict[DocType, str] = {
    DocType.BROCHURE: "MARKETING BROCHURE",
    DocType.FLYER: "LEASING FLYER",
    DocType.SITE_PLAN: "SITE PLAN",
    DocType.FLOOR_PLAN: "FLOOR PLAN",
    DocType.AERIAL_PHOTO: "AERIAL PHOTOGRAPH",
    DocType.LEASE: "INDUSTRIAL LEASE AGREEMENT",
    DocType.RENT_ROLL: "RENT ROLL",
    DocType.TAX_BILL: "PROPERTY TAX RECEIPT",
    DocType.INSPECTION_REPORT: "PROPERTY CONDITION INSPECTION REPORT",
    DocType.TITLE_REPORT: "PRELIMINARY TITLE REPORT",
    DocType.SURVEY: "ALTA/NSPS LAND TITLE SURVEY",
    DocType.ESTOPPEL: "TENANT ESTOPPEL CERTIFICATE",
}


def _ascii(value: str) -> str:
    return value.encode("ascii", "replace").decode("ascii")


def write_pdf(path: Path, title: str, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", style="B", size=15)
    pdf.multi_cell(0, 9, _ascii(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("helvetica", size=11)
    for line in lines:
        pdf.multi_cell(0, 6, _ascii(line), new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))


def write_image_only_pdf(path: Path) -> None:
    """A scan: valid PDF, drawings only, no text layer. Needs OCR to read."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(225, 222, 215)
    pdf.rect(10, 10, 190, 277, style="F")
    pdf.set_fill_color(120, 120, 120)
    for row in range(30):
        pdf.rect(20, 25 + row * 8, 120 + (row * 37) % 50, 2.5, style="F")
    pdf.output(str(path))


def write_truncated_pdf(path: Path, title: str, lines: list[str]) -> None:
    """An upload that stopped half way: PDF header present, body and trailer missing."""
    write_pdf(path, title, lines)
    data = path.read_bytes()
    path.write_bytes(data[: len(data) // 3])


def write_corrupt_pdf(path: Path) -> None:
    """A '.pdf' that is really an error page saved by a browser: the pipeline must not crash."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("<html><body>Error 502: upstream timeout while exporting document</body></html>\n", "utf-8")
