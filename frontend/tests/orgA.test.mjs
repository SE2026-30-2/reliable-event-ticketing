import test from 'node:test';
import assert from 'node:assert/strict';
import { buildEventPatch, capabilities, centsToVnd, parseGuests, validateEventForm, vndToCents } from '../src/pages/EventWorkspace/workspaceUtils.js';

test('vndToCents multiplies whole VND by 100 and rejects decimals/separators', () => {
  assert.equal(vndToCents('50000'), 5000000);
  assert.equal(vndToCents('0'), 0);
  for (const bad of ['', '1.5', '1,000', '-1', '1e3', '9'.repeat(16)]) assert.throws(() => vndToCents(bad));
  assert.equal(centsToVnd(5000000), '50000');
});
test('capabilities follow status and end time', () => {
  const future = new Date(Date.now() + 864e5).toISOString(), past = new Date(Date.now() - 864e5).toISOString();
  assert.deepEqual(capabilities({ status: 'DRAFT', endsAt: future }), { edit: true, publish: true, cancel: true, sell: true, invite: true, voidTicket: true });
  const c = capabilities({ status: 'CANCELLED', endsAt: future });
  assert.equal(c.edit || c.cancel || c.sell || c.invite, false);
  assert.equal(capabilities({ status: 'PUBLISHED', endsAt: past }).sell, false);
});
test('parseGuests validates lines, duplicates and size', () => {
  assert.deepEqual(parseGuests('An Nguyen, an@x.vn\nBình, binh@x.vn'), [{ name: 'An Nguyen', email: 'an@x.vn' }, { name: 'Bình', email: 'binh@x.vn' }]);
  assert.throws(() => parseGuests('')); assert.throws(() => parseGuests('no email'));
  assert.throws(() => parseGuests('A, a@x.vn\nB, A@x.vn'), /trùng/);
  assert.throws(() => parseGuests(Array.from({ length: 201 }, (_, i) => `N${i}, n${i}@x.vn`).join('\n')));
});
test('buildEventPatch sends only changed fields and clearSalesSchedule', () => {
  const ev = { name: 'A', venue: 'V', description: '', bannerUrl: '', category: 'MUSIC', startsAt: '2030-01-01T10:00:00Z', endsAt: '2030-01-01T12:00:00Z', salesStartAt: '2029-12-01T00:00:00Z', salesEndAt: '2029-12-31T00:00:00Z' };
  const same = { name: 'A', venue: 'V', description: '', bannerUrl: '', category: 'MUSIC', startsAt: ev.startsAt, endsAt: ev.endsAt, salesStartAt: ev.salesStartAt, salesEndAt: ev.salesEndAt };
  assert.deepEqual(buildEventPatch(ev, same), {});
  assert.deepEqual(buildEventPatch(ev, { ...same, name: 'B' }), { name: 'B' });
  assert.deepEqual(buildEventPatch(ev, { ...same, salesStartAt: '', salesEndAt: '' }), { clearSalesSchedule: true });
});
test('validateEventForm checks order of dates', () => {
  assert.ok(validateEventForm({ name: '', startsAt: '', endsAt: '' }).name);
  const e = validateEventForm({ name: 'x', startsAt: '2030-01-02T00:00:00Z', endsAt: '2030-01-01T00:00:00Z' });
  assert.ok(e.endsAt);
  assert.ok(validateEventForm({ name: 'x', startsAt: '2030-01-01T00:00:00Z', endsAt: '2030-01-02T00:00:00Z', salesStartAt: '2030-01-01T00:00:00Z', salesEndAt: '2030-01-03T00:00:00Z' }).salesEndAt);
});
