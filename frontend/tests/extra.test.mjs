// WP-DSL1b pure-logic tests for the extra building blocks (no DOM).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { computeOffset, formatClock, milestoneFor, nextTickDelay, remainingMs, spokenRemaining, stageFor, toEpochMs } from '../src/hooks/countdownLogic.js';
import { areaPath, donutArcs, labelStride, linePath, linearScale, niceScale, pointXs, ratioPercent, summarizeSeries } from '../src/components/ui/chartMath.js';
import {
  bannerModel, clampQuantity, dateTabParts, edgeEnabledIndex, eventCardStatus, filterOptions, foldText, fromLocalInputValue, jsonSummary, localPreview,
  matchesTypedConfirm, nextEnabledIndex, resolveResult, roveIndex, safeParseJson, toLocalInputValue, validateImageFile, TICKET_STATES, HAPTIC_PATTERNS,
} from '../src/components/ui/extraLogic.js';

test('countdown stages follow motion-spec thresholds', () => {
  const at = (s) => stageFor(s * 1000);
  assert.equal(at(301), 'calm'); assert.equal(at(300), 'notice'); assert.equal(at(121), 'notice'); assert.equal(at(120), 'attention');
  assert.equal(at(31), 'attention'); assert.equal(at(30), 'final'); assert.equal(at(1), 'final'); assert.equal(stageFor(0), 'expired');
  assert.equal(stageFor(null), null);
});
test('countdown uses the server offset, never goes negative and null without expiresAt', () => {
  const offset = computeOffset('2030-01-01T00:00:10Z', Date.parse('2030-01-01T00:00:00Z')); // device clock 10s behind
  assert.equal(offset, 10000);
  assert.equal(remainingMs('2030-01-01T00:01:00Z', Date.parse('2030-01-01T00:00:00Z'), offset), 50000);
  assert.equal(remainingMs('2030-01-01T00:00:05Z', Date.parse('2030-01-01T00:00:00Z'), offset), 0);
  assert.equal(remainingMs(undefined, 0, 0), null); assert.equal(remainingMs('garbage', 0, 0), null); assert.equal(toEpochMs(''), null);
});
test('countdown text, spoken sentence, milestones and tick alignment', () => {
  assert.equal(formatClock(9 * 60000 + 42000), '09:42'); assert.equal(formatClock(1), '00:01'); assert.equal(formatClock(3600000 + 5000), '1:00:05'); assert.equal(formatClock(-5), '00:00');
  assert.equal(spokenRemaining(150000), 'Còn khoảng 3 phút'); assert.equal(spokenRemaining(20000), 'Còn dưới 1 phút'); assert.equal(spokenRemaining(0), 'Đã hết thời gian giữ chỗ');
  assert.equal(milestoneFor('calm'), null); assert.equal(milestoneFor('notice'), 'Còn 5 phút'); assert.equal(milestoneFor('expired'), 'Đã hết thời gian giữ chỗ');
  assert.equal(nextTickDelay(2500), 500); assert.equal(nextTickDelay(3000), 1000); assert.equal(nextTickDelay(0), null); assert.ok(nextTickDelay(1001) >= 20);
});

test('chart math: nice scale, scales, paths, stride', () => {
  assert.deepEqual(niceScale(87, 4), { max: 100, ticks: [0, 25, 50, 75, 100] });
  assert.equal(niceScale(0).max, 1); assert.equal(niceScale(NaN).max, 1);
  assert.equal(linearScale(0, 10, 100, 0)(5), 50); assert.deepEqual(pointXs(3, 0, 10), [0, 5, 10]); assert.deepEqual(pointXs(1, 0, 10), [5]);
  assert.equal(linePath([[0, 1], [1, 2]]), 'M0 1L1 2');
  assert.equal(linePath([[0, 1], [1, null], [2, 3], [3, 4]]), 'M0 1M2 3L3 4', 'null breaks the line instead of interpolating');
  assert.equal(areaPath([[0, 1]], 10), ''); assert.ok(areaPath([[0, 1], [1, 2]], 10).endsWith('Z'));
  assert.equal(labelStride(7, 500), 1); assert.equal(labelStride(30, 300), 6); assert.equal(labelStride(0, 300), 1);
  assert.equal(ratioPercent(1, 3), 33.3); assert.equal(ratioPercent(5, 0), null); assert.equal(ratioPercent(9, 3), 100);
  const arcs = donutArcs([1, 1], 60, 60, 46); assert.equal(arcs.length, 2); assert.equal(arcs[1].end, 1); assert.deepEqual(donutArcs([0, 0], 0, 0, 1), []);
  assert.match(summarizeSeries(['a', 'b'], [1, 9]), /Cao nhất 9 \(b\), thấp nhất 1 \(a\)/); assert.equal(summarizeSeries([], []), 'Chưa có dữ liệu');
});

test('eventCardStatus: only server-derived states, no invented ones', () => {
  const now = Date.parse('2030-01-10T05:00:00Z');
  const base = { startsAt: '2030-01-15T12:00:00Z', endsAt: '2030-01-15T15:00:00Z', now };
  assert.equal(eventCardStatus(base).label, 'Còn 5 ngày');
  assert.equal(eventCardStatus({ ...base, salesStartAt: '2030-01-12T00:00:00Z' }).label, 'Sắp mở bán');
  assert.equal(eventCardStatus({ ...base, startsAt: '2030-01-01T00:00:00Z', endsAt: '2030-01-01T02:00:00Z' }).label, 'Đã kết thúc');
  assert.equal(eventCardStatus({ ...base, status: 'COMPLETED' }).label, 'Đã kết thúc');
  assert.equal(eventCardStatus({ ...base, status: 'CANCELLED' }).tone, 'danger');
  assert.equal(eventCardStatus({ ...base, soldOut: true }).label, 'Hết vé');
  assert.equal(eventCardStatus({ ...base, startsAt: '2030-01-10T01:00:00Z', endsAt: '2030-01-10T09:00:00Z' }).label, 'Đang diễn ra');
  assert.equal(eventCardStatus({ now }).label, '');
});
test('date tab parts use Asia/Ho_Chi_Minh', () => {
  assert.deepEqual({ ...dateTabParts('2027-01-10T18:30:00Z'), weekday: undefined, year: undefined }, { day: '11', month: 'THG 1', weekday: undefined, year: undefined }); // 01:30 next day in ICT
  assert.equal(dateTabParts('nope'), null);
});
test('quantity clamps', () => { assert.equal(clampQuantity(9, 0, 4), 4); assert.equal(clampQuantity(-3, 0, 4), 0); assert.equal(clampQuantity('x', 1, 4), 1); assert.equal(clampQuantity(2.9, 0, 4), 2); });

const OPTS = [{ label: 'Hà Nội' }, { label: 'Hải Phòng', disabled: true }, { label: 'Đà Nẵng', description: 'miền Trung' }, { label: 'Cần Thơ' }];
test('combobox: Vietnamese diacritic-insensitive filter and keyboard index', () => {
  assert.equal(foldText('Đà Nẵng'), 'da nang'); assert.deepEqual(filterOptions(OPTS, 'ha noi').map((o) => o.label), ['Hà Nội']);
  assert.deepEqual(filterOptions(OPTS, 'DA NANG').map((o) => o.label), ['Đà Nẵng']); assert.equal(filterOptions(OPTS, '').length, 4);
  assert.deepEqual(filterOptions(OPTS, 'trung').map((o) => o.label), ['Đà Nẵng'], 'description is searchable');
  assert.equal(nextEnabledIndex(OPTS, 0, 1), 2, 'skips the disabled option'); assert.equal(nextEnabledIndex(OPTS, 3, 1), 0, 'wraps'); assert.equal(nextEnabledIndex(OPTS, 0, -1), 3);
  assert.equal(nextEnabledIndex([], -1, 1), -1); assert.equal(edgeEnabledIndex(OPTS, 'first'), 0); assert.equal(edgeEnabledIndex(OPTS, 'last'), 3);
  assert.equal(roveIndex('ArrowRight', 2, 3), 0); assert.equal(roveIndex('ArrowLeft', 0, 3), 2); assert.equal(roveIndex('End', 0, 3), 2); assert.equal(roveIndex('a', 0, 3), null);
});
test('image validation messages (type, size, empty)', () => {
  const f = (type, size) => ({ type, size, name: 'a' });
  assert.equal(validateImageFile(f('image/png', 1000)).ok, true);
  assert.equal(validateImageFile(f('image/webp', 1000)).code, 'TYPE');
  assert.match(validateImageFile(f('application/pdf', 1000)).message, /Định dạng không được hỗ trợ.*PNG, JPG/);
  const big = validateImageFile(f('image/jpeg', 6 * 1024 * 1024)); assert.equal(big.code, 'SIZE'); assert.match(big.message, /6,0 MB.*5,0 MB/);
  assert.equal(validateImageFile(f('image/png', 0)).code, 'EMPTY'); assert.equal(validateImageFile(null).code, 'EMPTY');
});
test('local datetime <-> ISO in Asia/Ho_Chi_Minh round-trips', () => {
  assert.equal(toLocalInputValue('2027-01-10T11:00:00Z'), '2027-01-10T18:00'); assert.equal(fromLocalInputValue('2027-01-10T18:00'), '2027-01-10T11:00:00.000Z');
  assert.equal(fromLocalInputValue(toLocalInputValue('2030-12-31T20:30:00Z')), '2030-12-31T20:30:00.000Z'); assert.equal(toLocalInputValue('x'), ''); assert.equal(fromLocalInputValue(''), '');
  assert.equal(localPreview('2027-01-10T18:00'), 'Chủ nhật, 10/01/2027 · 18:00'); assert.equal(localPreview('2027-01-10', 'date'), 'Chủ nhật, 10/01/2027'); assert.equal(localPreview('bad'), '');
});
test('typed confirm and json helpers', () => {
  assert.equal(matchesTypedConfirm('  hủy ', 'HỦY'), true); assert.equal(matchesTypedConfirm('huy', 'HỦY'), false); assert.equal(matchesTypedConfirm('', ''), true); assert.equal(matchesTypedConfirm('', 'x'), false);
  assert.deepEqual(safeParseJson('{"a":1}'), { ok: true, value: { a: 1 } }); assert.equal(safeParseJson('{oops').ok, false); assert.deepEqual(safeParseJson({ b: 2 }), { ok: true, value: { b: 2 } });
  assert.equal(jsonSummary({ a: 1, b: 2 }), '{2 khóa}'); assert.equal(jsonSummary([1, 2, 3]), '[3 mục]'); assert.equal(jsonSummary([]), '[]'); assert.equal(jsonSummary('x'), '');
});
test('check-in result: provisional never uses authoritative wording, check icon or entry number', () => {
  const adm = resolveResult('ADMIT', true);
  assert.deepEqual([adm.headline, adm.showCheck, adm.showEntryNo, adm.authoritative, adm.live], ['CHO VÀO', true, true, true, 'assertive']);
  for (const [kind, auth] of [['PROVISIONAL_ADMIT', true], ['PROVISIONAL_DENY', true], ['ADMIT', false], ['DENY', false]]) {
    const r = resolveResult(kind, auth);
    assert.equal(r.shape, 'provisional', kind); assert.equal(r.authoritative, false); assert.equal(r.showCheck, false); assert.equal(r.showEntryNo, false); assert.equal(r.live, 'polite');
    assert.ok(r.headline.startsWith('TẠM THỜI'), r.headline); assert.notEqual(r.headline, adm.headline); assert.match(r.note, /Chưa được máy chủ xác nhận/); assert.ok(!/ACCEPTED|Máy chủ xác nhận/.test(r.tag), r.tag);
  }
  assert.equal(resolveResult('DENY').shape, 'deny'); assert.equal(resolveResult('DUPLICATE').shape, 'duplicate'); assert.equal(resolveResult('???').kind, 'DENY');
  assert.match(resolveResult('DUPLICATE', false).tag, /Tạm thời/);
});
test('offline banner model: debounce gate, consequence wording, conflicts keep it open', () => {
  assert.equal(bannerModel({ online: false, offlineConfirmed: false }).kind, 'hidden');
  assert.match(bannerModel({ online: false, offlineConfirmed: true, pending: 2 }).text, /TẠM THỜI.*2 lượt/);
  assert.equal(bannerModel({ online: true, syncState: 'syncing', pending: 4 }).text, 'Đang đồng bộ 4 lượt quét');
  assert.equal(bannerModel({ online: true, syncState: 'synced' }).kind, 'synced'); assert.equal(bannerModel({ online: true, syncState: 'synced', conflicts: 2 }).kind, 'conflict'); assert.equal(bannerModel().kind, 'hidden');
});
test('ticket states cover the card states and haptic patterns match the motion spec', () => {
  assert.deepEqual(Object.keys(TICKET_STATES), ['ISSUED', 'USED', 'CANCELLED', 'TRANSFERRED', 'EXPIRED', 'REFUND_PROTECTED']);
  assert.deepEqual(HAPTIC_PATTERNS.duplicate, [90, 60, 90, 60, 90]); assert.deepEqual(HAPTIC_PATTERNS.admit, [80]);
});
