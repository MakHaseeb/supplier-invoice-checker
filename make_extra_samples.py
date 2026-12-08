"""Makes 2 extra SAMPLE files to test the "could not read" lane.

1. scan_invoice.pdf  - a PDF that is only a picture of an invoice (like a scan),
                       so it has no real text inside.
2. broken_invoice.pdf - a file with a .pdf name that is not a real PDF.

Run with:  .venv/bin/python make_extra_samples.py
"""

import io
import json
from pathlib import Path

from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont

EXTRA_DIR = Path(__file__).parent / "samples_extra"

# The lines drawn inside the picture. Nobody can copy this text from the PDF.
SCAN_LINES = [
    "SAMPLE - FAKE DATA - NOT A REAL INVOICE",
    "TAX INVOICE",
    "Gulf Scan Trading LLC",
    "Tax Registration Number (TRN): 101122334400003",
    "Invoice Number: INV-9001",
    "Invoice Date: 2026-11-26",
    "Amount (excluding VAT): AED 1,000.00",
    "VAT 5%: AED 50.00",
    "Total Amount Due: AED 1,050.00",
]


def draw_invoice_picture():
    """Draws the invoice lines onto a white picture and returns it as PNG bytes."""
    image = Image.new("RGB", (900, 600), "white")
    pen = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=28)
    y = 30
    for line in SCAN_LINES:
        pen.text((30, y), line, fill="black", font=font)
        y += 55
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


def make_scan_pdf():
    """Makes a one-page PDF that contains only the picture, no text."""
    pdf = FPDF()
    pdf.add_page()
    pdf.image(draw_invoice_picture(), x=10, y=10, w=190)
    pdf.output(str(EXTRA_DIR / "scan_invoice.pdf"))


def make_broken_file():
    """Makes a file called .pdf that is really just plain text, so it cannot be opened."""
    (EXTRA_DIR / "broken_invoice.pdf").write_text("SAMPLE - this is not a real PDF file.\n")


def write_answers():
    """Writes the expected result for the two extra files."""
    answers = {
        "note": "SAMPLE data. Both files should end in Needs review with a 'Could not read' reason.",
        "files": [
            {"file": "scan_invoice.pdf", "kind": "scan_no_text", "expected_result": "fail"},
            {"file": "broken_invoice.pdf", "kind": "broken_file", "expected_result": "fail"},
        ],
    }
    (EXTRA_DIR / "answers_extra.json").write_text(json.dumps(answers, indent=2))


def main():
    """Makes the folder and the two extra test files."""
    EXTRA_DIR.mkdir(exist_ok=True)
    make_scan_pdf()
    make_broken_file()
    write_answers()
    print(f"Made 2 extra files in {EXTRA_DIR}")


if __name__ == "__main__":
    main()
