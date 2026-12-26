/* A deliberately narrow, event-level model of one fixed-price invoice.
   Amounts are integer minor units. Never initiates a payment or calls a network. */
'use strict';
const invoice = {
  id: 'INV-91',
  currency: 'USD',
  due: 12000
};
const examples = [
  ['Retry or second charge?', [
    [1, 'N1', 'AUTH', 'A1', 'INV-91', 'USD', 12000, '-'],
    [2, 'N2', 'CAPTURE', 'C1', 'INV-91', 'USD', 12000, '-'],
    [2, 'N3', 'CAPTURE', 'C1', 'INV-91', 'USD', 12000, '-'],
    [3, 'N4', 'CAPTURE', 'C9', 'INV-99', 'USD', 12000, '-'],
    [4, 'N5', 'CAPTURE', 'C2', 'INV-91', 'USD', 12000, '-'],
    [6, 'N6', 'REFUND', 'F1', 'INV-91', 'USD', 12000, 'C2']
  ]],
  ['Split shipment', [
    [1, 'N1', 'AUTH', 'A1', 'INV-91', 'USD', 12000, '-'],
    [2, 'N2', 'CAPTURE', 'C1', 'INV-91', 'USD', 8000, '-'],
    [3, 'N3', 'CAPTURE', 'C2', 'INV-91', 'USD', 4000, '-']
  ]],
  ['Unmatched credit', [
    [1, 'N1', 'CAPTURE', 'C1', 'INV-91', 'USD', 12000, '-'],
    [2, 'N2', 'REFUND', 'F2', 'INV-91', 'USD', 12000, 'C3']
  ]],
  ['Conflicting payloads', [
    [1, 'N1', 'CAPTURE', 'C1', 'INV-91', 'USD', 12000, '-'],
    [2, 'N2', 'CAPTURE', 'C1', 'INV-91', 'USD', 11000, '-']
  ]]
];

function reconcile(rows, cutoff) {
  if (!Array.isArray(rows) || rows.length > 100 || !Number.isInteger(cutoff) || cutoff < 1 || cutoff > 30)
    throw Error('Use up to 100 events and a day between 1 and 30.');
  const incoming = new Map(),
    unique = new Map(),
    lines = [],
    issues = new Set(),
    credits = new Map();
  let gross = 0,
    refund = 0,
    full = 0;
  for (const row of rows) {
    if (!Array.isArray(row) || row.length !== 8 || !Number.isInteger(row[0]) || row[0] < 1 || row[0] > 30 ||
      ![1, 2, 3, 4, 5, 7].every(i => typeof row[i] === 'string' && /^[A-Z0-9-]{1,24}$/.test(row[i])) ||
      !['AUTH', 'CAPTURE', 'REFUND'].includes(row[2]) || !Number.isSafeInteger(row[6]) ||
      row[6] < 1 || row[6] > 1e9 || [1, 3, 4].some(i => row[i] === '-') || ((row[2] === 'REFUND') === (row[7] === '-')))
      throw Error('Check the eight fields, event type, positive cents and refund parent. Use uppercase letters, digits and dashes for IDs.');
    const [day, msg, kind, ref, order, currency, amount, parent] = row;
    const entry = {
      day,
      msg,
      kind,
      ref,
      amount,
      parent,
      reason: ''
    };
    lines.push(entry);
    if (day > cutoff) {
      entry.reason = 'After cutoff';
      continue
    }
    if (order !== invoice.id) {
      entry.reason = 'Other invoice';
      continue
    }
    if (currency !== invoice.currency) {
      entry.reason = 'Currency mismatch';
      issues.add(entry.reason);
      continue
    }
    const signature = JSON.stringify(row.slice(2)),
      prev = incoming.get(msg),
      other = unique.get(ref);
    if ((prev && prev !== signature) || (other && other.signature !== signature)) {
      entry.reason = 'Conflicting identifier';
      issues.add(entry.reason);
      continue
    }
    incoming.set(msg, signature);
    if (prev || other) {
      entry.reason = prev ? 'Replayed message' : 'Same operation';
      continue
    }
    unique.set(ref, {
      ...entry,
      signature
    });
    if (kind === 'AUTH') {
      entry.reason = 'Hold only';
      continue
    }
    if (kind === 'CAPTURE') {
      gross += amount;
      full += Number(amount === invoice.due);
      entry.reason = 'Captured';
    } else {
      credits.set(parent, (credits.get(parent) || 0) + amount);
      entry.reason = 'Credit against ' + parent;
    }
  }
  for (const [ref, value] of credits) {
    const base = unique.get(ref);
    if (!base || base.kind !== 'CAPTURE' || base.amount < value) issues.add('Credit lacks sufficient linked capture');
    else refund += value;
  }
  const net = gross - refund;
  let state = 'Incomplete capture history';
  if (issues.size) state = 'Manual reconciliation required';
  else if (full >= 2) state = net > invoice.due ? 'Possible duplicate · balance outstanding' : 'Repeated capture · excess offset';
  else if (net > invoice.due) state = 'Excess amount · check split captures';
  else if (gross === invoice.due) state = 'No duplicate visible';
  else if (gross > invoice.due) state = 'Excess captured · credit present';
  return {
    lines,
    issues: [...issues],
    state,
    gross,
    refund,
    net,
    full,
    blocked: issues.size > 0
  };
}
if (typeof module !== 'undefined') module.exports = {
  invoice,
  examples,
  reconcile
};
