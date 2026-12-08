# Supplier Invoice Checker (n8n + Gemini)

Reads supplier invoice PDFs from email, checks the UAE 5% VAT maths, logs every invoice to a Google Sheet, and sends anything wrong or unreadable to a person with a plain-English reason.

> All invoices, suppliers and TRNs in this repo are **fake SAMPLE data** made by a script.

## The problem
A retailer in Dubai receives supplier invoices as PDF attachments. An accounts clerk opens each one, checks that VAT is 5% of the amount and that amount + VAT = total, types it into a sheet, and watches for the same invoice being sent twice. It is slow, and a missed mistake means overpaying VAT or paying one invoice twice.

## The result
Tested live (real emails, workflow switched on, Gemini free tier) with 10 sample invoices, 3 of them with planted mistakes: wrong VAT, wrong total, and a repeated invoice number.

| Run | Correct decisions | Fields read right | The one miss |
|---|---|---|---|
| 1 | 9 of 10 | 63 of 70 | Gemini split its answer into 2 parts; the code read only the first (fixed) |
| 2 | 9 of 10 | 63 of 70 | Gemini wrapped its JSON in a code box (fixed) |
| 3 | 9 of 10 | 63 of 70 | Google's AI service was unavailable (503) after all retries; re-sending it passed |

- **Wrong approvals: 0.** No bad invoice was ever marked as passed.
- **Planted mistakes caught: 9 of 9** (3 in each run).
- **Unreadable files: 2 of 2** (an image-only scan and a broken file) went to review with "Could not read".
- **Speed:** each n8n run took about 6 to 28 seconds (one run handles 1 to 6 invoices). The manual time is an estimate, not measured.

Every miss went to a person with a reason. Nothing was guessed.

## How it works
The design rule is **the AI reads, plain code decides.** Gemini only copies 7 fields from the text. A JavaScript Code node does the maths and decides pass or fail, so the AI can never approve an invoice.

```
Email with a PDF arrives (Gmail label "invoice-test")
        |
[Gmail Trigger] -> [Extract from File: PDF to text]
        |
[Gemini: copy 7 fields as JSON]
        |    supplier_name, trn, invoice_number, invoice_date, amount, vat, total
        v
[Code "judge": VAT = 5% of amount?  amount + VAT = total?  (0.01 AED allowed)]
        |
[Sheets: read Invoices] -> [Code: duplicate check (same number + same supplier)]
        |
[Sheets: append a row to Invoices]   (every invoice, pass or fail)
        |
     [If: needs_review?]
   yes |                         no |
       v                            v
[Sheets: row in Needs review]   [Gmail: confirm receipt to the sender]
       |
[Gmail: email the reason to the reviewer]
```

The reasons a person can see:
- `VAT is 240.00 but 5% of 4000.00 is 200.00`
- `Total is 7900.00 but amount plus VAT is 7875.00`
- `Duplicate invoice number INV-2042 for this supplier, already logged as passed on ...`
- `Could not read: missing trn, amount` (read the invoice by hand)
- `AI service error: ... Send the invoice again later.` (resend, do not read by hand)

## Tools
| Tool | Job | Why this one | Alternative not picked |
|---|---|---|---|
| n8n (self-hosted in Docker) | runs the workflow | free, visual, common in automation jobs | Zapier (multi-step flows need a paid plan) |
| Gmail Trigger | starts when a labelled email with a PDF arrives | built in, no code | a Python IMAP script |
| Extract from File | PDF to text | free and built in | sending the PDF straight to Gemini |
| Google Gemini (Flash Lite, temperature 0) | copies the 7 fields | free tier, good at reading messy text | regex patterns (break on a new layout) |
| Code node (JavaScript) | VAT maths, pass or fail, duplicates | exact and testable, never guesses | asking the AI to do the maths |
| Google Sheets | Invoices and Needs review logs | free, easy for an accounts team to read | a database such as Postgres (too much for this size) |
| Gmail Send | reason emails and confirmations | same account, no extra service | a Slack message |

## Safety
- **Fake data only.** Samples are made by `make_samples.py`; no real invoices or documents.
- **Narrow trigger.** The workflow only reads emails with the `invoice-test` label and a PDF attachment.
- **The AI cannot approve.** Gemini's text is treated as data, never instructions; code checks every number and missing or broken answers go to review.
- **Money maths in fils** (1 AED = 100 fils) to avoid rounding errors.
- **No secrets in the repo.** n8n keeps credentials encrypted and never exports them. The exported workflow has placeholders instead of the email address, sheet ID and Gmail label, and no pinned data.
- **No loops.** Outgoing emails never use the "SAMPLE invoice" subject and never attach a PDF, so the trigger cannot pick them up.

## Known limits
- Tested on 10 clean, text-based PDFs in one layout, written by me, on one day. Not proven on real scans, Arabic text, stamps, many layouts or high volume.
- Duplicates are matched by invoice number plus supplier (TRN, or name as a backup), and only against invoices that passed.
- Within one run, invoices are matched to their email by position.
- The confirmation email finds the sender by email subject, so subjects in one run must differ.
- For unreadable invoices the review email subject is blank ("Needs review: - "); the reason is in the body.
- The "AI service error" reason is tested outside n8n only, because the free-tier outage could not be triggered on demand.

## Run it yourself
1. Start n8n in Docker:
   ```bash
   docker run -d --name n8n-invoice -p 5678:5678 -e GENERIC_TIMEZONE=Asia/Dubai -e TZ=Asia/Dubai -v n8n_invoice_data:/home/node/.n8n docker.n8n.io/n8nio/n8n:latest
   ```
   Open http://localhost:5678 and create the owner account.
2. In Google Cloud, create a project, enable the Gmail, Sheets and Drive APIs, and make an OAuth client (Testing mode is enough) with the redirect URI `http://localhost:5678/rest/oauth2-credential/callback`. Get a free Gemini API key from Google AI Studio.
3. In n8n, import `workflow/supplier_invoice_checker.json` and connect your own Gmail, Google Sheets and Gemini credentials.
4. Make a Google Sheet with two tabs, `Invoices` and `Needs review`, each with these headers:
   `email_subject, supplier_name, trn, invoice_number, invoice_date, amount, vat, total, vat_ok, total_ok, status, reason, checked_at`
5. Replace the 3 placeholders in the workflow: pick your sheet where it says `YOUR_GOOGLE_SHEET_ID`, your Gmail label where it says `YOUR_GMAIL_LABEL_ID`, and your address where it says `your-email@example.com`.
6. Make the sample invoices:
   ```bash
   python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
   ```
   ```bash
   python make_samples.py
   ```
7. Email each PDF to yourself with the subject `SAMPLE invoice 01` (and so on), with a Gmail filter that adds the label. Publish the workflow.
8. Download the Invoices tab as CSV to `results/invoices.csv` and score it:
   ```bash
   python score_run.py
   ```

## Project files
| Path | What it is |
|---|---|
| `workflow/supplier_invoice_checker.json` | the n8n workflow, with placeholders |
| `n8n_code/03_check_invoice.js` | the judge: VAT and total checks, reasons |
| `n8n_code/06_duplicate_check.js` | the duplicate check, oldest email first |
| `n8n_code/05_email_message.txt` | the reason email text |
| `make_samples.py` | makes 10 fake invoices and their answer key |
| `make_extra_samples.py` | makes an image-only scan and a broken file |
| `score_run.py` | compares the sheet export with the answer key |
| `samples/`, `samples_extra/` | the fake PDFs and answer keys |
| `results/` | sheet exports and scores of each run |
| `notes.md` | design notes and full results |
