import test from 'node:test';
import assert from 'node:assert/strict';
import { attendancePercent, attentionView, barWidths, compareDelta, phaseInfo, severityInfo, soldPercent } from '../src/pages/EventWorkspace/dashboardUtils.js';

test('compareDelta compares with the previous window and says nothing when both are empty', () => {
  assert.equal(compareDelta(0, 0, 30), undefined);
  assert.deepEqual(compareDelta(150, 100, 30), { direction: 'up', text: '+50% so với 30 ngày trước' });
  assert.deepEqual(compareDelta(50, 100, 7), { direction: 'down', text: '-50% so với 7 ngày trước' });
  assert.equal(compareDelta(100, 100, 30).direction, 'flat');
  assert.equal(compareDelta(10, 0, 30).direction, 'up');
  assert.equal(compareDelta(0, 10, 30).text, '-100% so với 30 ngày trước');
});

test('attendancePercent is null (not 0%) when nothing was eligible', () => {
  assert.equal(attendancePercent({ eligible: 0, attended: 0 }), null);
  assert.equal(attendancePercent(undefined), null);
  assert.equal(attendancePercent({ eligible: 8, attended: 6 }), 75);
  assert.equal(attendancePercent({ eligible: 3, attended: 1 }), 33);
});

test('attentionView points to the page of that event that fixes the problem', () => {
  const id = 'e1';
  assert.equal(attentionView({ kind: 'NO_TICKET_TYPES', eventId: id }).to, '/manage/events/e1/ticket-types');
  assert.equal(attentionView({ kind: 'NO_ACTIVE_DEVICE', eventId: id }).to, '/manage/events/e1/devices');
  assert.equal(attentionView({ kind: 'LIVE_NOW', eventId: id }).to, '/manage/events/e1/live');
  assert.equal(attentionView({ kind: 'DRAFT_STARTING_SOON', eventId: id }).to, '/manage/events/e1/settings');
  const refund = attentionView({ kind: 'REFUND_REQUIRED', eventId: id, count: 2 });
  assert.match(refund.title, /^2 khoản hoàn tiền/);
  assert.equal(refund.to, '/manage/events/e1/reports');
  assert.match(attentionView({ kind: 'EMAIL_FAILED', eventId: id, count: 1200 }).title, /^1\.200 email/);
  assert.match(attentionView({ kind: 'LOW_STOCK', eventId: id, ticketType: 'VIP', remaining: 5, quota: 100 }).title, /“VIP” sắp hết: còn 5\/100/);
  assert.match(attentionView({ kind: 'SOLD_OUT', eventId: id, ticketType: 'VIP' }).title, /“VIP” đã hết/);
  assert.equal(attentionView({ kind: 'NEW_KIND', eventId: 'a b' }).to, '/manage/events/a%20b');
});

test('soldPercent clamps and hides an unknown quota; barWidths scale to the largest event', () => {
  assert.equal(soldPercent({ quota: 0, issued: 0 }), null);
  assert.equal(soldPercent({ quota: 200, issued: 50 }), 25);
  assert.equal(soldPercent({ quota: 10, issued: 99 }), 100);
  assert.deepEqual(barWidths([{ netCents: 300 }, { netCents: 150 }, { netCents: 1 }]), [100, 50, 2]);
  assert.deepEqual(barWidths([]), []);
  assert.deepEqual(barWidths([{ netCents: 0 }]), [0]);
});

test('unknown phases and severities fall back instead of throwing', () => {
  assert.equal(phaseInfo('LIVE').label, 'Đang diễn ra');
  assert.equal(phaseInfo('???').tone, 'neutral');
  assert.equal(severityInfo('HIGH').tone, 'danger');
  assert.equal(severityInfo('x').tone, 'info');
});
