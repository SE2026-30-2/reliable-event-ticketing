import test from 'node:test';
import assert from 'node:assert/strict';
import { parseDiscovery, buildDiscoveryParams, cardProps, saleWindow, describeFailure, validQuote, maxUnits, isSoldOut } from '../src/pages/pub/pubLogic.js';

test('parseDiscovery clamps and validates', () => {
  const p = parseDiscovery(new URLSearchParams('q=' + 'a'.repeat(120) + '&category=BAD&page=0'));
  assert.equal(p.q.length, 100); assert.equal(p.qTooLong, true); assert.equal(p.category, ''); assert.equal(p.page, 1);
  assert.equal(parseDiscovery(new URLSearchParams('category=MUSIC&page=3')).page, 3);
});
test('buildDiscoveryParams resets page and drops empties', () => {
  const n = buildDiscoveryParams(new URLSearchParams('q=a&page=4'), { category: 'MUSIC' }, { resetPage: true });
  assert.equal(n.toString(), 'q=a&category=MUSIC');
  assert.equal(buildDiscoveryParams(n, { q: '' }).has('q'), false);
});
test('cardProps shows price only when present', () => {
  assert.equal(cardProps({ eventId: 'x', name: 'n' }).fromPriceCents, null);
  assert.equal(cardProps({ eventId: 'x', name: 'n', minPriceCents: 0 }).fromPriceCents, 0);
  assert.equal(cardProps({ eventId: 'a b', name: 'n' }).to, '/events/a%20b');
});
test('saleWindow states', () => {
  const now = Date.parse('2030-01-10T00:00:00Z'); const h = (n) => new Date(now + n * 3600e3).toISOString();
  assert.equal(saleWindow({ status: 'CANCELLED' }, now).key, 'cancelled');
  assert.equal(saleWindow({ status: 'PUBLISHED', endsAt: h(-1) }, now).key, 'ended');
  assert.equal(saleWindow({ status: 'PUBLISHED', endsAt: h(99), salesStartAt: h(5), salesEndAt: h(50) }, now).key, 'upcoming');
  assert.equal(saleWindow({ status: 'PUBLISHED', endsAt: h(99), salesStartAt: h(-5), salesEndAt: h(-1) }, now).key, 'closed');
  assert.equal(saleWindow({ status: 'PUBLISHED', endsAt: h(999), salesStartAt: h(-5), salesEndAt: h(10) }, now).key, 'closing');
  assert.equal(saleWindow({ status: 'PUBLISHED', endsAt: h(999) }, now).onSale, true);
});
test('describeFailure', () => {
  assert.equal(describeFailure({ response: { status: 429, data: { message: 'too many unpaid reservations' } } }).kind, 'hold');
  assert.equal(describeFailure({ response: { status: 400, data: { message: 'Coupon cannot be used: unknown code' } } }).kind, 'coupon');
  assert.equal(describeFailure({ response: { status: 403 } }).kind, 'verify');
  assert.equal(describeFailure(new Error('x')).kind, 'network');
});
test('quote and quantity rules', () => {
  assert.equal(validQuote({ grossCents: 10, discountCents: 2, totalCents: 8 }), true);
  assert.equal(validQuote({ grossCents: 10, discountCents: 2, totalCents: 9 }), false);
  assert.equal(maxUnits({ bundleSize: 3 }), 3); assert.equal(maxUnits({}), 10);
  assert.equal(isSoldOut({ remaining: 1, bundleSize: 2 }), true);
});
