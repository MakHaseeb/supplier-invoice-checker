// The judge. Gemini only copied the facts; this code decides pass or fail.

const VAT_RATE = 0.05;
const REQUIRED_FIELDS = [
  'supplier_name', 'trn', 'invoice_number', 'invoice_date',
  'amount', 'vat', 'total',
];

// Turns Gemini's text answer into fields. Gives back null if it is not valid JSON.
// Gemini sometimes splits one answer into several pieces ("parts"), so we join them all first.
// It sometimes wraps the JSON in a code box (```json ... ```) or adds words around it,
// so we keep only the text from the first { to the last }.
function readGeminiAnswer(item) {
  try {
    const pieces = item.content.parts.map((part) => part.text || '');
    const text = pieces.join('');
    const start = text.indexOf('{');
    const end = text.lastIndexOf('}');
    if (start === -1 || end <= start) return null;
    return JSON.parse(text.slice(start, end + 1));
  } catch (error) {
    return null;
  }
}

// Turns "2000.00" into the number 2000. Gives back null if it is not a real number.
function toNumber(value) {
  if (value === null || value === undefined || value === '') return null;
  const number = Number(String(value).replace(/,/g, ''));
  return Number.isFinite(number) ? number : null;
}

// Turns AED into fils (1 AED = 100 fils) so tiny rounding errors cannot creep in.
function toFils(aed) {
  return Math.round(aed * 100);
}

// Reads the email subject from the first node, for the sheet.
function getEmailSubject() {
  try {
    return $('Gmail Trigger').item.json.subject;
  } catch (error) {
    return null;
  }
}

// Builds the final result that the next nodes receive.
function buildResult(fields, status, reason, vatOk, totalOk) {
  return {
    email_subject: getEmailSubject(),
    supplier_name: fields.supplier_name ?? null,
    trn: fields.trn ?? null,
    invoice_number: fields.invoice_number ?? null,
    invoice_date: fields.invoice_date ?? null,
    amount: fields.amount ?? null,
    vat: fields.vat ?? null,
    total: fields.total ?? null,
    vat_ok: vatOk,
    total_ok: totalOk,
    status: status,
    reason: reason,
    checked_at: new Date().toLocaleString('en-GB', { timeZone: 'Asia/Dubai' }),
  };
}

// Step 0: if the AI service itself failed (for example Google was busy), say so plainly,
// because the person's next action is different: send it again later, not read it by hand.
const geminiItem = $input.item.json;
if (geminiItem.error) {
  const fullMessage = String(geminiItem.error.message || geminiItem.error);
  const shortMessage = fullMessage.split(' - ')[0].slice(0, 100);
  return { json: buildResult({}, 'needs_review', 'AI service error: ' + shortMessage + '. Send the invoice again later.', null, null) };
}

// Step 1: unpack Gemini's answer. If it is not valid JSON, a person must look.
const answer = readGeminiAnswer(geminiItem);
if (answer === null) {
  return { json: buildResult({}, 'needs_review', 'Could not read: the AI answer was not valid.', null, null) };
}

// Step 2: every one of the 7 fields must be present.
const missing = REQUIRED_FIELDS.filter(
  (name) => answer[name] === null || answer[name] === undefined || answer[name] === ''
);
if (missing.length > 0) {
  return { json: buildResult(answer, 'needs_review', 'Could not read: missing ' + missing.join(', '), null, null) };
}

// Step 3: amount, VAT and total must be real numbers.
const amount = toNumber(answer.amount);
const vat = toNumber(answer.vat);
const total = toNumber(answer.total);
if (amount === null || vat === null || total === null) {
  return { json: buildResult(answer, 'needs_review', 'Could not read: amount, VAT or total is not a number', null, null) };
}

// Step 4: the two checks, each allowed to be off by 0.01 AED (1 fils).
const amountFils = toFils(amount);
const vatFils = toFils(vat);
const totalFils = toFils(total);
const expectedVatFils = amountFils * VAT_RATE;

const vatOk = Math.abs(vatFils - expectedVatFils) <= 1 + 1e-9;
const totalOk = Math.abs(amountFils + vatFils - totalFils) <= 1 + 1e-9;

// Step 5: say what went wrong, in plain English, for the email.
const problems = [];
if (!vatOk) {
  problems.push('VAT is ' + vat.toFixed(2) + ' but 5% of ' + amount.toFixed(2) + ' is ' + (expectedVatFils / 100).toFixed(2));
}
if (!totalOk) {
  problems.push('Total is ' + total.toFixed(2) + ' but amount plus VAT is ' + ((amountFils + vatFils) / 100).toFixed(2));
}

const status = problems.length === 0 ? 'passed' : 'needs_review';
const reason = problems.length === 0 ? 'All checks passed' : problems.join('; ');
return { json: buildResult({ ...answer, amount, vat, total }, status, reason, vatOk, totalOk) };
