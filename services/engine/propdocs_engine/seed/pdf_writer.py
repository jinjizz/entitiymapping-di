"""Write small but real PDFs (text layer included) plus one deliberately corrupt file."""

import time
from pathlib import Path
from random import Random

from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFilter, ImageFont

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

SCAN_DPI = 150
SCANNED_ON = time.gmtime(1_735_689_600)  # fixed, so the same seed writes the same bytes
SCAN_SIZE = (1275, 1650)  # US letter at SCAN_DPI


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


def write_scanned_pdf(path: Path, title: str, lines: list[str], rng: Random) -> None:
    """A real scan: the page as a slightly crooked, speckled grey image with no text layer. Only OCR can read it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    page = Image.new("L", SCAN_SIZE, color=rng.randint(236, 250))
    draw = ImageDraw.Draw(page)
    draw.text((130, 140), title, font=ImageFont.load_default(44), fill=30)
    for row, line in enumerate(lines):
        draw.text((130, 250 + row * 62), line, font=ImageFont.load_default(32), fill=rng.randint(30, 75))
    for _ in range(600):
        x, y = rng.randrange(SCAN_SIZE[0]), rng.randrange(SCAN_SIZE[1])
        draw.ellipse((x, y, x + 1, y + 1), fill=rng.randint(120, 200))
    page = page.rotate(rng.uniform(-0.9, 0.9), resample=Image.Resampling.BICUBIC, fillcolor=245)
    page.filter(ImageFilter.GaussianBlur(0.7)).save(
        path, format="PDF", resolution=SCAN_DPI, creationDate=SCANNED_ON, modDate=SCANNED_ON)


def write_image_only_pdf(path: Path) -> None:
    """An illegible scan: valid PDF, grey bars only, nothing even OCR can read."""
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
