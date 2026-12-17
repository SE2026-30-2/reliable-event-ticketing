import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { formatMoney, formatDate, formatTime, formatDateTime, formatDateRange, statusInfo, STATUS_MAP, TONES } from '../src/components/ui/format.js';
import { navigationFor, spacesFor } from '../src/components/layout/navigation.js';

// ---- WCAG contrast of the design tokens declared in src/index.css ----
const css = fs.readFileSync(new URL('../src/index.css', import.meta.url), 'utf8');
const tokens = Object.fromEntries([...css.matchAll(/--color-([a-z0-9-]+):\s*(#[0-9a-f]{6})\s*;/gi)].map((m) => [m[1], m[2]]));
const lum = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
export const ratio = (a, b) => { const [x, y] = [lum(tokens[a]), lum(tokens[b])].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

// Literal colours used by GateShell status pills (not tokens). Keep in sync with STATUS_TONE in components/layout/GateShell.jsx.
Object.assign(tokens, { 'pill-ok': '#0f3b22', 'pill-ok-text': '#c7f2d6', 'pill-warn': '#3a2c07', 'pill-bad': '#3b1410', 'pill-bad-text': '#ffd9d5', 'pill-idle': '#1c2a33', 'pill-idle-text': '#dbe6eb' });

// [foreground, background, minimum]: 4.5 = AA body text, 3 = AA large text / UI component boundary & icons.
// Palette "Giay & Muc" (DEC-M15); mirrors docs/design/batch-13/phase-06/tools/contrast-results.md.
export const PAIRS = [
  ['ink-900', 'surface', 4.5], ['ink-900', 'surface-muted', 4.5], ['ink-700', 'surface', 4.5], ['ink-600', 'surface', 4.5], ['ink-600', 'surface-muted', 4.5],
  ['ink-500', 'surface', 4.5], ['ink-500', 'surface-muted', 4.5], ['ink-500', 'ink-100', 4.5], ['ink-500', 'surface-sunken', 4.5],
  ['ink-0', 'brand-600', 4.5], ['ink-0', 'brand-700', 4.5], ['brand-600', 'surface', 4.5], ['brand-700', 'surface', 4.5], ['brand-700', 'surface-muted', 4.5],
  ['brand-700', 'brand-50', 4.5], ['brand-800', 'brand-50', 4.5], ['brand-800', 'brand-100', 4.5], ['ink-0', 'ink-900', 4.5],
  ['brand-200', 'brand-900', 4.5], ['brand-200', 'brand-950', 4.5], ['brand-100', 'brand-950', 4.5], ['ink-0', 'brand-950', 4.5], ['brand-300', 'brand-950', 4.5],
  ['ink-950', 'accent-400', 4.5], ['ink-950', 'accent-500', 4.5], ['ink-900', 'accent-400', 4.5], ['ink-900', 'accent-100', 4.5], ['accent-700', 'accent-50', 4.5], ['accent-700', 'accent-100', 4.5],
  ['success-800', 'success-50', 4.5], ['warning-800', 'warning-50', 4.5], ['danger-800', 'danger-50', 4.5], ['info-800', 'info-50', 4.5],
  ['ink-0', 'success-600', 4.5], ['ink-0', 'warning-600', 4.5], ['ink-0', 'danger-600', 4.5], ['ink-0', 'info-600', 4.5], ['danger-600', 'surface', 4.5], ['info-600', 'surface', 4.5],
  ['success-600', 'surface', 3], ['warning-600', 'surface', 3],
  ['ink-400', 'surface', 3], ['brand-500', 'surface', 3], ['brand-500', 'surface-muted', 3],
  // Gate (dark) surface
  ['gate-text', 'gate-bg', 4.5], ['gate-muted', 'gate-bg', 4.5], ['gate-muted', 'gate-raised', 4.5], ['accent-400', 'gate-bg', 4.5],
  ['ink-0', 'gate-admit', 4.5], ['ink-0', 'gate-deny', 4.5], ['ink-0', 'gate-duplicate', 4.5], ['gate-provisional-text', 'gate-provisional-bg', 4.5],
  ['gate-admit', 'gate-bg', 3], ['accent-100', 'pill-warn', 4.5], ['pill-ok-text', 'pill-ok', 4.5], ['pill-bad-text', 'pill-bad', 4.5], ['pill-idle-text', 'pill-idle', 4.5],
];

test('every declared text/UI colour pair meets WCAG 2.x AA', () => {
  const rows = PAIRS.map(([fg, bg, min]) => ({ fg, bg, min, ratio: ratio(fg, bg) }));
  if (process.env.DESIGN_CONTRAST_TABLE) for (const r of rows) console.log(`| ${r.fg} | ${r.bg} | ${r.ratio.toFixed(2)} | ${r.min} | ${r.ratio >= r.min ? 'Đạt' : 'KHÔNG ĐẠT'} |`);
  const failing = rows.filter((r) => r.ratio < r.min);
  assert.deepEqual(failing, []);
});

// ---- Money (DEC-M11: cents are 1/100 dong) ----
test('formatMoney divides by 100 and formats as vi-VN dong', () => {
  assert.equal(formatMoney(125000000), '1.250.000 ₫');
  assert.equal(formatMoney(50000), '500 ₫');
  assert.equal(formatMoney(150), '1,5 ₫');
  assert.equal(formatMoney('125000000'), '1.250.000 ₫');
});
test('formatMoney: zero is "Miễn phí" only on request; invalid input is empty', () => {
  assert.equal(formatMoney(0), '0 ₫');
  assert.equal(formatMoney(0, { freeLabel: true }), 'Miễn phí');
  assert.equal(formatMoney(100, { freeLabel: true }), '1 ₫');
  for (const bad of [null, undefined, '', 'abc', NaN, Infinity]) assert.equal(formatMoney(bad), '');
});

// ---- DateTime (Asia/Ho_Chi_Minh, UTC+7, no DST) ----
test('date helpers render Asia/Ho_Chi_Minh regardless of host zone', () => {
  assert.equal(formatDateTime('2030-12-01T11:00:00Z'), '18:00, 01/12/2030');
  assert.equal(formatDate('2030-12-31T18:00:00Z'), '01/01/2031'); // crosses midnight in ICT
  assert.equal(formatTime('2030-12-01T16:59:00Z'), '23:59');
  assert.equal(formatTime('2030-12-01T17:00:00Z'), '00:00'); // h23, never "24:00"
  assert.equal(formatDateRange('2030-12-01T11:00:00Z', '2030-12-01T14:30:00Z'), '18:00 – 21:30, 01/12/2030');
  assert.equal(formatDateRange('2030-12-01T11:00:00Z', '2030-12-02T14:30:00Z'), '18:00, 01/12/2030 – 21:30, 02/12/2030');
  for (const bad of [null, undefined, '', 'not-a-date']) assert.equal(formatDateTime(bad), '');
});

// ---- Status ----
test('status labels follow the phase-03 table and always carry an icon name', () => {
  assert.deepEqual(statusInfo('ticket', 'ISSUED'), { label: 'Hợp lệ', tone: 'success', icon: 'check' });
  assert.equal(statusInfo('payment', 'UNDER_REVIEW').label, 'Đang đối soát');
  for (const [domain, map] of Object.entries(STATUS_MAP)) {
    for (const [key, info] of Object.entries(map)) {
      assert.ok(info.label && info.icon, `${domain}.${key} needs label+icon (status is never colour-only)`);
      assert.ok(TONES.includes(info.tone), `${domain}.${key} tone`);
    }
  }
});
test('offline check-in outcomes are never presented as a confirmed success', () => {
  for (const key of ['PROVISIONAL_ADMIT', 'PROVISIONAL_DENY']) {
    const info = statusInfo('checkin', key);
    assert.notEqual(info.tone, 'success');
    assert.match(info.label, /^Tạm thời/);
    assert.doesNotMatch(info.label, /Đã vào/);
  }
});
test('unknown status degrades to a neutral chip showing the raw code', () => {
  assert.deepEqual(statusInfo('ticket', 'WEIRD'), { label: 'WEIRD', tone: 'neutral', icon: 'help' });
  assert.equal(statusInfo('nope', undefined).label, 'Không xác định');
});

// ---- Role-aware navigation (phase-02/03 + 04) ----
const labels = (variant, roles) => navigationFor(variant, { roles }).map((i) => i.label);
test('navigation never exposes the scanner, and audit only to ADMIN (DEC-C03)', () => {
  for (const variant of ['public', 'customer', 'organizer', 'admin']) for (const roles of [[], ['CUSTOMER'], ['ORGANIZER'], ['ADMIN']]) {
    const all = navigationFor(variant, { roles }).map((i) => `${i.label} ${i.to}`).join(' ').toLowerCase();
    assert.doesNotMatch(all, /soát vé|checkin/);
    if (!roles.includes('ADMIN')) assert.doesNotMatch(all, /audit/);
  }
  assert.ok(navigationFor('admin', { roles: ['ADMIN'] }).some((i) => i.to === '/admin/audit'));
});
test('admin nav is filtered by role; organizer cannot see admin-only items', () => {
  assert.ok(labels('admin', ['ADMIN']).includes('Người dùng'));
  assert.ok(labels('admin', ['ADMIN']).includes('Nhật ký audit'));
  assert.ok(!labels('admin', ['ORGANIZER']).includes('Người dùng'));
  assert.equal(labels('admin', ['ORGANIZER']).length, 0);
  assert.ok(labels('organizer', ['ORGANIZER']).includes('Sự kiện của tôi'));
  assert.ok(labels('organizer', ['ORGANIZER']).includes('Thiết bị cổng'));
});
test('workspace switcher lists only spaces the roles allow', () => {
  const names = (roles) => spacesFor({ roles }).map((x) => x.key);
  assert.deepEqual(names(['CUSTOMER']), ['customer']);
  assert.deepEqual(names(['ORGANIZER']), ['customer', 'organizer']);
  assert.deepEqual(names(['ADMIN']), ['customer', 'organizer', 'admin']);
  assert.deepEqual(names([]), []);
});

// ---- "Giay & Muc" tokens, self-hosted fonts and motion tokens ----
test('theme declares the approved palette anchors, display font and motion tokens', () => {
  assert.equal(tokens['brand-600'], '#0c6277');
  assert.equal(tokens['accent-400'], '#f2b93b');
  assert.equal(tokens['ink-50'], '#f8f5ef');
  assert.equal(tokens['surface-muted'], '#f8f5ef');
  assert.match(css, /--font-display:\s*"Fraunces"/);
  assert.match(css, /--font-sans:\s*"Be Vietnam Pro"/);
  for (const t of ['--dur-instant', '--dur-fast', '--dur-base', '--dur-slow', '--dur-deliberate', '--ease-enter', '--ease-exit', '--ease-emphasis', '--shadow-ticket']) assert.match(css, new RegExp(`${t}:`));
});
test('fonts are self-hosted woff2 files with licences, no external font requests', () => {
  for (const f of ['BeVietnamPro-Regular', 'BeVietnamPro-Medium', 'BeVietnamPro-SemiBold', 'BeVietnamPro-Bold', 'Fraunces-VF']) {
    assert.ok(fs.statSync(new URL(`../public/fonts/${f}.woff2`, import.meta.url)).size > 10000, f);
    assert.ok(css.includes(`/fonts/${f}.woff2`), `${f} declared`);
  }
  for (const l of ['OFL-BeVietnamPro.txt', 'OFL-Fraunces.txt']) assert.ok(fs.existsSync(new URL(`../public/fonts/${l}`, import.meta.url)));
  assert.doesNotMatch(css, /fonts\.googleapis|fonts\.gstatic|https?:\/\/[^)]*\.(woff2?|ttf)/);
  assert.equal((css.match(/font-display:\s*swap/g) || []).length, 5);
});
