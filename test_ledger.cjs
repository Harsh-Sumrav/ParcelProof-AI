const assert = require('node:assert/strict'),
  {
    examples,
    reconcile
  } = require('./ledger.js');
const sample = examples[0][1],
  check = (rows, day = 6) => reconcile(rows, day);
assert.equal(check(sample, 1).net, 0);
assert.equal(check(sample, 2).gross, 12000);
assert.equal(check(sample, 3).gross, 12000);
assert.equal(check(sample, 4).net, 24000);
assert.equal(check(sample, 6).net, 12000);
assert.equal(check(sample, 6).full, 2);
assert.equal(check([...sample].reverse()).net, 12000);
assert.equal(check([...sample, ...sample]).net, 12000);
assert.equal(check(examples[1][1]).state, 'No duplicate visible');
assert(check(examples[2][1]).blocked);
assert(check(examples[3][1]).blocked);
const change = (i, x, j = 1) => {
  const row = sample[j].slice();
  row[i] = x;
  return row
};
assert(check([change(5, 'EUR')]).blocked);
assert(check([sample[1], change(3, 'C3')]).blocked);
assert(check([sample[1], change(7, 'C1', 5), [6, 'N9', 'REFUND', 'F9', 'INV-91', 'USD', 1, 'C1']]).blocked);
assert.throws(() => check([change(6, -1)]));
assert.throws(() => check([change(6, 1.2)]));
assert.throws(() => check([change(1, '<img>')]));
assert.throws(() => check([change(7, 'C9')]));
assert.throws(() => check(sample, 0));
console.log('19 ledger checks passed');
