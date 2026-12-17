import test from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'vite';
import { BUYER_DETAIL, blocksNewPayment, buyerDetail, buyerDetailKey, createPaymentMessage, MOCK_NOTICE, normalizeMethods } from '../src/utils/paymentPresentation.js';
import { REASON_MAX, canRefund, reasonProblem } from '../src/pages/AdminPaymentsPage/paymentUtils.js';

test('statusDetail from the server is authoritative and covers all seven states', () => {
  for (const key of Object.keys(BUYER_DETAIL)) assert.equal(buyerDetailKey({ status: 'PENDING', statusDetail: key }), key);
  assert.equal(Object.keys(BUYER_DETAIL).length, 7);
});

test('older payloads fall back to status; unknown input never reads as success', () => {
  assert.equal(buyerDetailKey({ status: 'COMPLETED' }), 'PAID');
  assert.equal(buyerDetailKey({ status: 'PENDING' }), 'AWAITING_PAYMENT');
  assert.equal(buyerDetailKey({ status: 'WEIRD', statusDetail: 'PAID_MAYBE' }), 'UNDER_REVIEW');
  assert.equal(buyerDetailKey(null), 'UNDER_REVIEW');
});

test('under-review and refund states block a new payment; failure does not', () => {
  for (const k of ['UNDER_REVIEW', 'REFUND_PENDING', 'REFUND_PROCESSING', 'PAID']) assert.equal(blocksNewPayment({ statusDetail: k }), true);
  assert.equal(blocksNewPayment({ statusDetail: 'FAILED' }), false);
});

test('buyer text is Vietnamese and never echoes raw failureReason', () => {
  const text = JSON.stringify(buyerDetail({ status: 'FAILED', failureReason: 'vnp_ResponseCode=24 internal stack' }));
  assert.ok(!text.includes('vnp_'));
});

test('methods: VNPay first, unknown codes (including FREE) are dropped, MOCK only when the server lists it', () => {
  assert.deepEqual(normalizeMethods({ methods: [{ code: 'MOCK' }, { code: 'VNPAY' }, { code: 'FREE' }] }).map((m) => m.code), ['VNPAY', 'MOCK']);
  assert.deepEqual(normalizeMethods({ methods: [{ code: 'VNPAY' }] }).map((m) => m.code), ['VNPAY']);
  assert.deepEqual(normalizeMethods(null), []);
});

test('create-payment errors map to friendly Vietnamese messages', () => {
  assert.match(createPaymentMessage({ response: { status: 403 } }), /không được dùng/);
  assert.match(createPaymentMessage({ response: { status: 409, data: { message: 'SQL error' } } }), /không khả dụng/);
  assert.ok(!createPaymentMessage({ response: { status: 500, data: { message: 'NullPointerException' } } }).includes('Exception'));
});

test('refund reason is mandatory and capped at 500 characters; in-flight refunds cannot be resubmitted', () => {
  assert.ok(reasonProblem('   '));
  assert.ok(reasonProblem('x'.repeat(REASON_MAX + 1)));
  assert.equal(reasonProblem('x'.repeat(REASON_MAX)), '');
  const base = { provider: 'VNPAY', status: 'COMPLETED', amountCents: 100 };
  assert.equal(canRefund(base), true);
  assert.equal(canRefund({ ...base, refundState: 'UNCONFIRMED' }), false);
  assert.equal(canRefund({ ...base, provider: 'MOCK' }), false);
});

test('MOCK checkout shows the mandatory simulated-payment notice and VNPay is omitted when the server does not offer it', () => {
  assert.equal(MOCK_NOTICE, 'Thanh toán thử nghiệm — Không phát sinh giao dịch tiền thật.');
  assert.deepEqual(normalizeMethods({ methods: [{ code: 'MOCK', purpose: 'CUSTOMER' }] }).map((m) => m.code), ['MOCK']);
  assert.deepEqual(normalizeMethods({ methods: [] }), []);
});

test('paymentError preserves local validation/mismatch errors while mapping network failures', async () => {
  const server = await createServer({ cacheDir: 'tmp/payment-unit-vite-cache', server: { middlewareMode: true, ws: false }, appType: 'custom' });
  try {
    const { paymentError } = await server.ssrLoadModule('/src/services/adminPaymentService.js');
    assert.equal(paymentError(new Error('Phản hồi tra cứu không khớp mã giao dịch.')), 'Phản hồi tra cứu không khớp mã giao dịch.');
    assert.equal(paymentError(new Error('Cần nhập lý do hoàn tiền (tối đa 500 ký tự).')), 'Cần nhập lý do hoàn tiền (tối đa 500 ký tự).');
    assert.match(paymentError(Object.assign(new Error('Network Error'), { isAxiosError: true, code: 'ERR_NETWORK' })), /Không nhận được phản hồi/);
  } finally {
    await server.close();
  }
});
