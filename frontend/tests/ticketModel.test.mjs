import test from 'node:test';
import assert from 'node:assert/strict';
import { ticketVisualState, isUpcoming, qrReasonText, transferReasonText, waitlistGroups, apiErrorText, isEmailNotVerifiedError, isEmail, shortId } from '../src/pages/tickets/ticketModel.js';

const NOW = Date.parse('2026-12-17T10:00:00Z');
const base = { status: 'ISSUED', event: { startsAt: '2026-12-20T10:00:00Z', endsAt: '2026-12-20T14:00:00Z', status: 'PUBLISHED' } };

test('visual state follows server status and reason', () => {
  assert.equal(ticketVisualState(base, NOW), 'ISSUED');
  assert.equal(ticketVisualState({ ...base, status: 'TRANSFERRED' }, NOW), 'TRANSFERRED');
  assert.equal(ticketVisualState({ ...base, status: 'VOID' }, NOW), 'CANCELLED');
  assert.equal(ticketVisualState({ ...base, unavailableReasonCode: 'ALREADY_USED' }, NOW), 'USED');
  assert.equal(ticketVisualState({ ...base, unavailableReasonCode: 'REFUND_IN_PROGRESS' }, NOW), 'REFUND_PROTECTED');
  assert.equal(ticketVisualState({ ...base, event: { ...base.event, status: 'CANCELLED' } }, NOW), 'CANCELLED');
  assert.equal(ticketVisualState({ ...base, event: { endsAt: '2026-12-10T10:00:00Z' } }, NOW), 'EXPIRED');
});
test('upcoming excludes past and cancelled', () => {
  assert.ok(isUpcoming(base, NOW));
  assert.ok(!isUpcoming({ ...base, status: 'CANCELLED' }, NOW));
});
test('reason split between QR and transfer', () => {
  assert.equal(qrReasonText({ unavailableReasonCode: 'TRANSFER_CLOSED' }), null);
  assert.match(transferReasonText({ unavailableReasonCode: 'TRANSFER_CLOSED' }), /hạn/);
  assert.match(qrReasonText({ unavailableReasonCode: 'EVENT_CANCELLED' }), /hủy/);
});
test('waitlist grouping treats expired offers as ended', () => {
  const g = waitlistGroups([
    { entryId: 1, status: 'OFFERED', offerExpiresAt: '2026-12-17T11:00:00Z' },
    { entryId: 2, status: 'OFFERED', offerExpiresAt: '2026-12-17T09:00:00Z' },
    { entryId: 3, status: 'WAITING' }, { entryId: 4, status: 'CONVERTED' },
  ], NOW);
  assert.deepEqual(g.offers.map((e) => e.entryId), [1]);
  assert.deepEqual(g.waiting.map((e) => e.entryId), [3]);
  assert.deepEqual(g.ended.map((e) => e.entryId), [2, 4]);
});
test('error text and helpers', () => {
  assert.match(apiErrorText({ response: { status: 409, data: { code: 'SELF_TRANSFER' } } }), /chính bạn/);
  assert.match(apiErrorText({ response: { status: 429 } }), /quá nhanh/);
  assert.match(apiErrorText({ response: { status: 403, data: { message: 'x' } } }), /xác minh email/);
  assert.equal(isEmailNotVerifiedError({ response: { status: 403, data: { message: 'Forbidden' } } }, { emailVerified: true }), false);
  assert.equal(isEmailNotVerifiedError({ response: { status: 403, data: { message: 'Email address must be verified' } } }, { emailVerified: true }), true);
  assert.equal(apiErrorText({ response: { status: 403, data: { message: 'Forbidden' } } }, 'fallback', { emailVerified: true }), 'Forbidden');
  assert.equal(apiErrorText({ response: { data: { message: 'x' } } }), 'x');
  assert.ok(isEmail('a@b.vn')); assert.ok(!isEmail('a@b'));
  assert.equal(shortId('9308cf9b-8c6c'), '9308CF9B');
});
