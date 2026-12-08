// Duplicate check for EVERY invoice in this run (one poll can bring several emails).
// Sorts the invoices by the time their email arrived (oldest first), so the FIRST
// invoice received is the original and a later copy is the duplicate.
// Compares each invoice with rows already in the Invoices sheet AND with invoices
// earlier in this same run. Returns one item per invoice.
// Use in a Code node, mode: Run Once for All Items.

// Makes text easy to compare: no spaces at the ends, all capital letters.
function clean(value) {
  return String(value ?? '').trim().toUpperCase();
}

// Says whether an earlier invoice is the same invoice as the new one.
// Same invoice number AND the same supplier (TRN, or the supplier name as a backup).
function isSameInvoice(earlier, invoice) {
  const sameNumber = clean(earlier.invoice_number) === clean(invoice.invoice_number);
  const sameTrn = clean(earlier.trn) !== '' && clean(earlier.trn) === clean(invoice.trn);
  const sameName =
    clean(earlier.supplier_name) !== '' && clean(earlier.supplier_name) === clean(invoice.supplier_name);
  return sameNumber && (sameTrn || sameName);
}

// Marks an invoice as a duplicate and explains why, keeping any earlier problem.
function markDuplicate(invoice, earlier) {
  const duplicateReason =
    'Duplicate invoice number ' + invoice.invoice_number +
    ' for this supplier, already logged as passed on ' + earlier.checked_at;
  const reason =
    invoice.status === 'needs_review' ? invoice.reason + '; ' + duplicateReason : duplicateReason;
  return { ...invoice, status: 'needs_review', reason: reason };
}

// Puts the invoices in the order their emails arrived, oldest first.
// Every node keeps the items in the same order, so invoice number i belongs to email number i.
// Gmail lists the newest email first, so when two times are equal the later position is older.
function sortOldestFirst(invoices, emails) {
  const entries = invoices.map((invoice, position) => {
    const email = emails.length === invoices.length ? emails[position] : null;
    const time = email ? Date.parse(email.date) : NaN;
    return { invoice, position, time: Number.isNaN(time) ? null : time };
  });
  entries.sort((a, b) => {
    if (a.time !== null && b.time !== null && a.time !== b.time) return a.time - b.time;
    return b.position - a.position;
  });
  return entries.map((entry) => entry.invoice);
}

// All invoices the judge node (Code in JavaScript) checked in this run, oldest email first.
const invoices = sortOldestFirst(
  $('Code in JavaScript').all().map((item) => item.json),
  $('Gmail Trigger').all().map((item) => item.json)
);

// Rows already in the Invoices sheet. Only accepted (passed) rows count as originals.
const accepted = $input.all()
  .map((item) => item.json)
  .filter((row) => clean(row.status) === 'PASSED');

// Check each invoice in order. A passed invoice joins the accepted list,
// so a later copy in the same run is caught too.
const results = [];
for (const invoice of invoices) {
  let result = invoice;
  if (clean(invoice.invoice_number) !== '') {
    const earlier = accepted.find((row) => isSameInvoice(row, invoice));
    if (earlier) {
      result = markDuplicate(invoice, earlier);
    }
  }
  if (result.status === 'passed') {
    accepted.push(result);
  }
  results.push({ json: result });
}

return results;
