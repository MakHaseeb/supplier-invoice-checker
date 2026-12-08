"""Makes 10 fake SAMPLE supplier invoices (PDF) and answers.json.

Run with:  .venv/bin/python make_samples.py
"""

import json
from pathlib import Path

from fpdf import FPDF

SAMPLES_DIR = Path(__file__).parent / "samples"

# The 10 invoices: (supplier, TRN, invoice number, date, amount).
# VAT and total are worked out below, then three of them are spoiled on purpose.
BASE_INVOICES = [
    ("Al Barsha Fresh Foods LLC", "100234567800003", "INV-1001", "2026-11-02", 2000.00),
    ("Sharjah Packaging Supplies FZE", "100345678900003", "INV-2042", "2026-11-04", 5400.00),
    ("Jebel Ali Cleaning Co LLC", "100456789000003", "INV-0317", "2026-11-05", 1250.00),
    ("Deira Office Furniture LLC", "100567890100003", "INV-7788", "2026-11-09", 4000.00),
    ("Marina Dairy Trading LLC", "100678901200003", "INV-5510", "2026-11-11", 860.50),
    ("Ajman Stationery House LLC", "100789012300003", "INV-0094", "2026-11-12", 3150.00),
    ("Dubai Hills Beverages LLC", "100890123400003", "INV-3306", "2026-11-16", 7500.00),
    ("Al Quoz Hardware Trading LLC", "100901234500003", "INV-8120", "2026-11-18", 980.00),
    # Invoice 9 is a repeat of invoice 2 (same supplier, same invoice number).
    ("Sharjah Packaging Supplies FZE", "100345678900003", "INV-2042", "2026-11-23", 5400.00),
    ("Abu Dhabi Uniform Works LLC", "101012345600003", "INV-6671", "2026-11-25", 2210.00),
]


def build_invoices():
    """Turns the base list into full invoices and plants the 3 mistakes."""
    invoices = []
    for number, (supplier, trn, inv_no, date, amount) in enumerate(BASE_INVOICES, start=1):
        vat = round(amount * 0.05, 2)
        total = round(amount + vat, 2)
        kind = "clean"
        caught_by = "none"

        if number == 4:
            # Wrong VAT: 6% was charged instead of 5%. The total matches the wrong VAT.
            vat = round(amount * 0.06, 2)
            total = round(amount + vat, 2)
            kind = "wrong_vat"
            caught_by = "maths"
        if number == 7:
            # Wrong total: VAT is right but the total is AED 25 too high.
            total = round(amount + vat + 25.00, 2)
            kind = "wrong_total"
            caught_by = "maths"
        if number == 9:
            # Repeated invoice number: the maths is fine, only the number repeats.
            kind = "duplicate_invoice_number"
            caught_by = "duplicate_check"

        invoices.append(
            {
                "file": f"invoice_{number:02d}.pdf",
                "supplier": supplier,
                "trn": trn,
                "invoice_number": inv_no,
                "date": date,
                "amount": amount,
                "vat": vat,
                "total": total,
                "kind": kind,
                "caught_by": caught_by,
            }
        )
    return invoices


def money(value):
    """Formats a number like 5,400.00 for printing on the invoice."""
    return f"{value:,.2f}"


def write_pdf(invoice, path):
    """Draws one invoice as a simple one-page PDF marked SAMPLE."""
    pdf = FPDF()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 6, "SAMPLE - FAKE DATA - NOT A REAL INVOICE", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 14, "TAX INVOICE", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, invoice["supplier"], new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 12)
    pdf.cell(0, 7, f"Tax Registration Number (TRN): {invoice['trn']}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, f"Invoice Number: {invoice['invoice_number']}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, f"Invoice Date: {invoice['date']}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "Bill to: Sample Retail Trading LLC, Dubai, UAE", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)

    pdf.cell(0, 7, "Description: Goods supplied as per order", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.cell(0, 7, f"Amount (excluding VAT): AED {money(invoice['amount'])}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, f"VAT 5%: AED {money(invoice['vat'])}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 7, f"Total Amount Due: AED {money(invoice['total'])}", new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(path))


def write_answers(invoices):
    """Writes answers.json: the answer key we score the workflow against."""
    answers = []
    for inv in invoices:
        expected = "pass" if inv["kind"] == "clean" else "fail"
        answers.append({**inv, "expected_result": expected})
    out = {
        "note": "SAMPLE data. caught_by says which check should catch the problem.",
        "invoices": answers,
    }
    (SAMPLES_DIR / "answers.json").write_text(json.dumps(out, indent=2))


def main():
    """Makes the samples folder, the 10 PDFs and answers.json."""
    SAMPLES_DIR.mkdir(exist_ok=True)
    invoices = build_invoices()
    for inv in invoices:
        write_pdf(inv, SAMPLES_DIR / inv["file"])
    write_answers(invoices)
    print(f"Made {len(invoices)} invoices in {SAMPLES_DIR}")


if __name__ == "__main__":
    main()
