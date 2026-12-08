# Project 2 notes: Supplier Invoice Checker (n8n)

## Problem
A UAE retailer gets supplier invoices as PDF email attachments. A clerk checks the VAT maths by hand and types each one into a sheet. Slow, and mistakes cost money (wrong 5% VAT = overpaying; a repeated invoice number = paying twice).

## What done means
10 of 10 sample invoices handled correctly: 7 clean ones logged in Invoices; the 3 planted mistakes (wrong VAT, wrong total, repeated invoice number) go to Needs review and I get an email with the reason. Before: a person checks by hand. After: score out of 10 and seconds per invoice. Caveat: 10 invoices written by me is a small clean test.

## Design rule
The AI reads, plain code decides. Gemini only copies 7 fields; a Code node decides pass or fail.

## Tools (reason / alternative not picked)
| Tool | Job | Why | Alternative |
|---|---|---|---|
| n8n in Docker | runs the workflow | free, visual, common in jobs | Zapier (paid for multi-step) |
| Gmail Trigger | starts on an email with a PDF | built in, no code | Python IMAP script |
| Extract From File (PDF) | PDF to text | free, built in | send PDF straight to Gemini |
| Gemini node | pulls out the 7 fields | free tier, same family as Project 1 | regex patterns (break on new layouts) |
| Code node | VAT = 5% of amount; amount + VAT = total (0.01 allowed) | exact, never guesses | ask Gemini to do the maths |
| Google Sheets | Invoices and Needs review sheets | free, used before | Postgres (overkill) |
| Gmail Send | emails the reason | same account | Slack message |

## Flow
```
Email with PDF arrives (test Gmail)
        |
[Gmail Trigger] -> [Extract From File: PDF to text]
        |
[Gemini: pull out the 7 fields]
        |
[Code: VAT = 5% of amount?  amount + VAT = total? (0.01 allowed)]
        |
        +--> [Sheets: row in Invoices]   (every invoice)
        |
   [IF: passed?]
     yes |          no |
         v             v
      (done)   [Sheets: row in Needs review] -> [Gmail: email me the reason]
```

## Results (Day 11, 8 Dec 2026, live: workflow published, real emails, Gemini free tier)
Scored with score_run.py against samples/answers.json. Files in results/.

| Run | What changed before it | Decisions | Fields | Miss and cause |
|---|---|---|---|---|
| 1 | batch and order fixes | 9 of 10 | 63 of 70 | 06: Gemini split its answer into 2 parts, our code read only part 1 (our bug, fixed) |
| 2 | join all parts | 9 of 10 | 63 of 70 | 10: Gemini wrapped JSON in a code box (fixed: keep text from first { to last }) |
| 3 | code-box clean-up | 9 of 10 | 63 of 70 | 03: Google "Service unavailable" (503) on all 3 tries, not our code |

After run 3: re-sending invoice 03 passed with all 7 fields right (recovery path works; not flagged as a duplicate because its first row was needs_review). Extra files: scan and broken both went to Needs review with "Could not read" (2 of 2).

Safety numbers across all 3 runs: wrong approvals 0 (no bad invoice ever passed); planted mistakes caught 9 of 9 (04 VAT, 07 total, 09 duplicate, in each run); every miss went to a person with a reason, nothing was guessed.

Time: n8n executions took about 6 to 28 seconds per run (one run handles 1 to 6 invoices). Manual checking time is an estimate, not measured.

What live testing found that single tests missed: (1) the judge Code node judged only the first invoice when several emails arrived in one poll; (2) the duplicate check took the newest email first, so a copy could be accepted and the original flagged; (3) Gemini output format varies (split answer, code box, commas) even at temperature 0; (4) the free tier can be unavailable for a moment.

What this does NOT prove: 10 clean, text-based PDFs written by me in one layout; one person's test runs; Gemini free tier on one day. Not proven on scans with real text, Arabic, stamps, many layouts or high volume.

Known limits: duplicates are found by invoice number plus supplier (TRN or name) against passed rows only; invoices are matched to their email by position in a run; confirmation emails find the sender by subject (subjects must differ); "Needs review" email subject is blank for unreadable invoices (reason is in the body); the reason message "AI service error" is tested outside n8n only.

## Links to later projects
Project 3 (RAG): AI answers only from retrieved documents. Project 4 (agent): AI picks tools, fixed rules limit what it may do. Same idea: AI reads or chooses, plain code decides.
