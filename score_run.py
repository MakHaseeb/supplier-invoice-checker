"""Scores the n8n workflow run against the answer key.

Steps to use it:
1. In Google Sheets open the Invoices tab, then File > Download > Comma Separated Values (.csv).
2. Save the file as results/invoices.csv in this project folder.
3. Run:  .venv/bin/python score_run.py

It reads samples/answers.json (the 10 invoices) and samples_extra/answers_extra.json
(the scan and the broken file), and compares them with the rows in the CSV.
"""

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
ANSWERS = ROOT / "samples" / "answers.json"
EXTRA_ANSWERS = ROOT / "samples_extra" / "answers_extra.json"
DEFAULT_CSV = ROOT / "results" / "invoices.csv"
SCORE_FILE = ROOT / "results" / "score.json"

TEXT_FIELDS = ["supplier_name", "trn", "invoice_number", "invoice_date"]
MONEY_FIELDS = ["amount", "vat", "total"]

# The answer key calls two fields by a shorter name than the sheet does.
ANSWER_KEY_NAMES = {"supplier_name": "supplier", "invoice_date": "date"}

# What the reason text should contain for each kind of invoice.
REASON_WORDS = {
    "clean": "All checks passed",
    "wrong_vat": "VAT is",
    "wrong_total": "Total is",
    "duplicate_invoice_number": "Duplicate invoice number",
}


def read_rows(csv_path):
    """Reads the CSV and returns a list of rows (each row is a dictionary)."""
    with open(csv_path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def to_number(text):
    """Turns text like '2,000.00' into a number. Gives back None if it is not a number."""
    try:
        return float(str(text).replace(",", "").strip())
    except ValueError:
        return None


def invoice_key(subject):
    """Finds which sample a row belongs to from its email subject (01 to 10, scan, broken)."""
    text = (subject or "").lower()
    number = re.search(r"sample invoice\s+(\d+)", text)
    if number:
        return number.group(1).zfill(2)
    if "scan" in text:
        return "scan"
    if "broken" in text:
        return "broken"
    return None


def group_rows(rows):
    """Groups the CSV rows by sample key and warns about rows that could not be matched."""
    grouped = {}
    for row in rows:
        key = invoice_key(row.get("email_subject"))
        if key is None:
            print("Warning: row with an unknown subject ignored:", row.get("email_subject"))
            continue
        grouped.setdefault(key, []).append(row)
    return grouped


def count_correct_fields(row, expected):
    """Counts how many of the 7 fields in the row match the answer key. Returns (count, list of wrong ones)."""
    wrong = []
    for name in TEXT_FIELDS:
        key_name = ANSWER_KEY_NAMES.get(name, name)
        if str(row.get(name, "")).strip() != str(expected[key_name]).strip():
            wrong.append(name)
    for name in MONEY_FIELDS:
        got = to_number(row.get(name, ""))
        if got is None or abs(got - float(expected[name])) > 0.005:
            wrong.append(name)
    return 7 - len(wrong), wrong


def score_main_invoices(grouped):
    """Scores the 10 sample invoices: decision, 7 fields and reason for each."""
    answers = json.loads(ANSWERS.read_text())["invoices"]
    results = []
    for item in answers:
        key = item["file"].replace("invoice_", "").replace(".pdf", "")
        rows = grouped.get(key, [])
        result = {"invoice": key, "kind": item["kind"], "found": len(rows) > 0}
        if not rows:
            results.append(result)
            continue
        row = rows[0]
        want = "passed" if item["expected_result"] == "pass" else "needs_review"
        result["rows_in_csv"] = len(rows)
        result["decision_ok"] = row.get("status", "").strip() == want
        result["fields_ok"], result["wrong_fields"] = count_correct_fields(row, item)
        result["reason_ok"] = REASON_WORDS[item["kind"]] in row.get("reason", "")
        result["reason"] = row.get("reason", "")
        results.append(result)
    return results


def score_extra_files(grouped):
    """Scores the scan and the broken file: both should be needs_review with 'Could not read'."""
    results = []
    for key in ["scan", "broken"]:
        rows = grouped.get(key, [])
        result = {"file": key, "found": len(rows) > 0}
        if rows:
            row = rows[0]
            result["ok"] = (
                row.get("status", "").strip() == "needs_review"
                and "Could not read" in row.get("reason", "")
            )
            result["reason"] = row.get("reason", "")
        results.append(result)
    return results


def print_report(main_results, extra_results):
    """Prints a plain table and the totals, and returns the totals."""
    print()
    print("Invoice  Kind                      Decision  Fields  Reason")
    for r in main_results:
        if not r["found"]:
            print(f"{r['invoice']:<8} {r['kind']:<25} NOT FOUND in the CSV")
            continue
        decision = "OK" if r["decision_ok"] else "WRONG"
        reason = "OK" if r["reason_ok"] else "WRONG"
        print(f"{r['invoice']:<8} {r['kind']:<25} {decision:<9} {r['fields_ok']}/7    {reason}")
        if r["wrong_fields"]:
            print("         wrong fields:", ", ".join(r["wrong_fields"]))
        if r["rows_in_csv"] > 1:
            print(f"         warning: {r['rows_in_csv']} rows for this invoice, only the first was scored")

    decisions = sum(1 for r in main_results if r.get("decision_ok"))
    fields = sum(r.get("fields_ok", 0) for r in main_results)
    reasons = sum(1 for r in main_results if r.get("reason_ok"))
    extras = sum(1 for r in extra_results if r.get("ok"))

    print()
    print(f"Decisions correct:      {decisions} of 10")
    print(f"Fields read correctly:  {fields} of 70")
    print(f"Reasons correct:        {reasons} of 10")
    for r in extra_results:
        state = "not found" if not r["found"] else ("OK" if r["ok"] else "WRONG")
        print(f"Extra file {r['file']:<7}:   {state}")
    print(f"Extra files correct:    {extras} of 2")
    return {"decisions": decisions, "fields": fields, "reasons": reasons, "extras": extras}


def main():
    """Reads the CSV, scores everything, prints the report and saves results/score.json."""
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CSV
    if not csv_path.exists():
        print(f"CSV file not found: {csv_path}")
        sys.exit(1)

    grouped = group_rows(read_rows(csv_path))
    main_results = score_main_invoices(grouped)
    extra_results = score_extra_files(grouped)
    totals = print_report(main_results, extra_results)

    SCORE_FILE.parent.mkdir(exist_ok=True)
    SCORE_FILE.write_text(
        json.dumps({"totals": totals, "invoices": main_results, "extra": extra_results}, indent=2)
    )
    print(f"\nSaved the details to {SCORE_FILE}")


if __name__ == "__main__":
    main()
