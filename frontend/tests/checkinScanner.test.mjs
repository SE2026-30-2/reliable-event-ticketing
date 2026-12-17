import test from 'node:test';
import assert from 'node:assert/strict';
import { newScanAttempt, interpretScanResponse, purgeLegacyStoredKey, UNRESOLVED_MESSAGE, KNOWN_OUTCOMES } from '../src/services/checkinService.js';
import { shouldSubmitFrame, validateImageFile, MAX_IMAGE_BYTES } from '../src/pages/CheckinPage/scannerRules.js';

const ok = (a, extra = {}) => ({ ticketId: 't1', outcome: 'ACCEPTED', entryNo: 1, serverReceivedAt: '2026-12-13T10:00:00Z', idempotencyKey: a.idempotencyKey, ...extra });

test('each deliberate scan gets a new logical id; a retry reuses the frozen attempt', () => {
  const a = newScanAttempt('p'), b = newScanAttempt('p');
  assert.notEqual(a.idempotencyKey, b.idempotencyKey);
  assert.ok(Object.isFrozen(a));
  assert.equal(newScanAttempt('p', new Date('2026-12-13T00:00:00Z'), () => 'k').clientCheckinAt, '2026-12-13T00:00:00.000Z');
});

test('only a fully valid 2xx body admits', () => {
  const a = newScanAttempt('p');
  assert.equal(interpretScanResponse(a, 200, ok(a)).result.outcome, 'ACCEPTED');
  for (const outcome of KNOWN_OUTCOMES.filter((o) => o !== 'ACCEPTED')) assert.equal(interpretScanResponse(a, 200, ok(a, { outcome, entryNo: null })).result.outcome, outcome);
  const bad = [ok(a, { entryNo: 0 }), ok(a, { entryNo: null }), ok(a, { ticketId: null }), ok(a, { outcome: 'MAYBE' }), ok(a, { serverReceivedAt: 'x' }),
    ok(a, { idempotencyKey: 'other' }), ok(a, { error: 'X' }), null, 'ACCEPTED', {}];
  for (const body of bad) assert.equal(interpretScanResponse(a, 200, body).kind, 'unresolved', JSON.stringify(body));
});

test('network, 5xx, 429, 4xx and 401 are never admissions; 409 is a conflict', () => {
  const a = newScanAttempt('p');
  for (const status of [400, 401, 403, 404, 429, 500, 502, 503, 504]) {
    const v = interpretScanResponse(a, status, ok(a));
    assert.equal(v.kind, 'unresolved');
    assert.equal(v.result, undefined);
  }
  assert.equal(interpretScanResponse(a, 409, { code: 'CHECKIN_REQUEST_CONFLICT' }).kind, 'conflict');
  assert.match(UNRESOLVED_MESSAGE, /Không cho phép vào cửa/);
});

test('frame dedupe, image validation and legacy key removal', () => {
  assert.equal(shouldSubmitFrame(null, 'a', 1000), true);
  assert.equal(shouldSubmitFrame({ value: 'a', at: 1000 }, 'a', 2000), false);
  assert.equal(shouldSubmitFrame({ value: 'a', at: 1000 }, 'a', 4001), true);
  assert.equal(shouldSubmitFrame({ value: 'a', at: 1000 }, 'b', 1100), true);
  assert.ok(validateImageFile(null));
  assert.ok(validateImageFile({ type: 'image/gif', size: 10 }));
  assert.ok(validateImageFile({ type: 'image/png', size: MAX_IMAGE_BYTES + 1 }));
  assert.equal(validateImageFile({ type: 'image/jpeg', size: 1000 }), '');
  const removed = [];
  purgeLegacyStoredKey({ removeItem: (k) => removed.push(k) });
  assert.deepEqual(removed, ['eventhub-device-key']);
  purgeLegacyStoredKey({ removeItem: () => { throw new Error('denied'); } });
});
