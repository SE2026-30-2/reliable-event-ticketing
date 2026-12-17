import test from 'node:test';
import assert from 'node:assert/strict';
import { settleCounts, totalOf } from '../src/pages/admin/counts.js';

const KEYS = ['GRANTED', 'ACTIVE', 'REVOKED', 'EXPIRED', 'CLOSED'];
const ok = (n) => ({ status: 'fulfilled', value: { content: [], totalElements: n } });
test('totalOf never turns a missing field into 0', () => {
  assert.equal(totalOf({ content: [] }), null);
  assert.equal(totalOf(undefined), null);
  assert.equal(totalOf({ totalElements: 4 }), 4);
  assert.equal(totalOf({ total: 7 }), 7);
});
test('real totals pass through when the parts add up (backend shape: content/totalElements)', () => {
  const r = settleCounts(KEYS, [ok(1), ok(1), ok(1), ok(0), ok(1)], 4);
  assert.deepEqual(r.counts, { GRANTED: 1, ACTIVE: 1, REVOKED: 1, EXPIRED: 0, CLOSED: 1 });
  assert.equal(r.consistent, true);
});
test('a failed call yields null (shown as dash), not 0', () => {
  const r = settleCounts(KEYS, [ok(1), { status: 'rejected', reason: new Error('x') }, ok(1), ok(0), ok(1)], 4);
  assert.equal(r.counts.ACTIVE, null);
  assert.equal(r.counts.GRANTED, 1);
});
test('counts that do not add up to the list total are all null, never a flat chart of zeros', () => {
  const r = settleCounts(KEYS, [ok(0), ok(0), ok(0), ok(0), ok(0)], 4);
  assert.equal(r.consistent, false);
  assert.ok(Object.values(r.counts).every((v) => v === null));
});
