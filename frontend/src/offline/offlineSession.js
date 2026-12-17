// BATCH-08 WP08-F: orchestrates the offline modules for the real scanner page. Framework-free so it is unit-testable.
// Invariants (never relaxed here): a local decision is PROVISIONAL and is never shown or stored as an authoritative ACCEPTED; only a per-item
// server acknowledgement changes a queue item; the watermark never deletes anything; any doubt (no bundle, clock, authority, lease, second tab)
// means "no offline decision" and the operator must scan online.
import { ServerClock, ClockState } from './clockPolicy.js';
import { newAuthority, transition, State } from './authority.js';
import { verifyTrustBundle, verifyQr } from './trustBundle.js';
import { decide, Decision } from './admission.js';
import { Item, kindFor, selectBatch, selectObservations, applyResponse, applyRequestFailure, applyBatchRefused, BATCH_MAX } from './syncCore.js';

export const Phase = Object.freeze({ OFF: 'OFF', PREPARING: 'PREPARING', READY: 'READY', DEGRADED: 'DEGRADED', TERMINATED: 'TERMINATED' });
const sha256hex = async (s) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))].map((b) => b.toString(16).padStart(2, '0')).join('');

export class OfflineSession {
  #api; #queue; #clock; #mono; #wall; #uuid; #state;
  constructor({ api, queue, clock = new ServerClock(), mono = () => performance.now(), wall = () => Date.now(), uuid = () => crypto.randomUUID() }) {
    this.#api = api; this.#queue = queue; this.#clock = clock; this.#mono = mono; this.#wall = wall; this.#uuid = uuid;
    this.#state = { phase: Phase.OFF, reason: 'NOT_PREPARED', authority: null, bundle: null, denied: new Set(), role: 'PRIMARY', lastSyncError: null, notice: null, leaseNotAfter: null };
  }

  /** Phase + reason + counters for the UI. `provisional` is always true for anything this session decides. */
  async status() {
    const items = await this.#queue.all();
    const count = (s) => items.filter((i) => i.state === s).length;
    const clock = this.#clock.now();
    let { phase, reason } = this.#state;
    if (phase === Phase.READY && (clock.state !== ClockState.CALIBRATED || this.#state.role !== 'PRIMARY')) { phase = Phase.DEGRADED; reason = this.#state.role !== 'PRIMARY' ? `ROLE_${this.#state.role}` : clock.state; }
    return { phase, reason, authority: this.#state.authority && { designationId: this.#state.authority.designationId, epoch: this.#state.authority.epoch, state: this.#state.authority.state },
      clockState: clock.state, leaseNotAfter: this.#state.leaseNotAfter, notice: this.#state.notice, lastSyncError: this.#state.lastSyncError,
      queue: { pending: count(Item.PENDING), sending: count(Item.SENDING), acked: count(Item.ACKED), blocked: count(Item.BLOCKED), total: items.length }, provisional: true };
  }

  /** Crash recovery: SENDING items have an unknown outcome and return to PENDING; server idempotency resolves duplicates. */
  recoverQueue() { return this.#queue.recover(); }

  setRole(mode) { this.#state.role = mode; }

  /** Online preparation: learn the authority, fetch + verify the bundle against the PINNED key, calibrate the clock. */
  async prepare(pinned, pinReason = null) {
    if (!pinned || (Array.isArray(pinned) && !pinned.length)) return this.#fail(Phase.OFF, pinReason || 'NO_PINNED_KEY');
    this.#state = { ...this.#state, phase: Phase.PREPARING, reason: 'PREPARING', notice: null };
    try {
      const a = await this.#api.authority();
      const open = a.status === 200 ? a.json?.authority : null;
      if (!open) return this.#fail(Phase.OFF, a.status === 200 ? 'NO_AUTHORITY' : `HTTP_${a.status}`);
      if (open.state !== State.ACTIVE) return this.#fail(Phase.OFF, `AUTHORITY_${open.state}`);
      const hb = await this.#lease(open.designationId, open.epoch);
      if (!hb.ok) return this.#fail(Phase.OFF, hb.reason);
      const b = await this.#api.bundle(open.designationId, open.epoch);
      if (b.status !== 200 || !b.json?.bundle) return this.#fail(Phase.OFF, b.json?.code || `HTTP_${b.status}`);
      const now = this.#clock.now();
      const verdict = await verifyTrustBundle(b.json.bundle, pinned, { clock: now, eventId: open.eventId });
      if (!verdict.ok) return this.#fail(Phase.OFF, verdict.reason);
      let authority = newAuthority({ designationId: open.designationId, eventId: open.eventId, deviceId: verdict.bundle.deviceId, epoch: open.epoch });
      authority = transition(authority, State.ACTIVE);
      this.#state = { ...this.#state, phase: Phase.READY, reason: 'READY', authority, bundle: verdict.bundle, denied: new Set((verdict.bundle.deniedTicketIds ?? []).map((t) => t.toLowerCase())) };
      await this.#queue.recover();
      return this.status();
    } catch { return this.#fail(Phase.OFF, 'NETWORK'); }
  }

  /** Heartbeat: re-calibrates and reports revocation. A non-ACTIVE answer terminates NEW provisional admissions; the queue is kept. */
  async heartbeat() {
    const a = this.#state.authority; if (!a) return this.status();
    try {
      const r = await this.#lease(a.designationId, a.epoch);
      if (!r.ok) this.#terminate(r.reason);
    } catch { /* offline: the clock simply ages and the session degrades by itself */ }
    return this.status();
  }

  async #lease(designationId, epoch) {
    const sent = this.#mono();
    const res = await this.#api.lease(designationId, epoch);
    const received = this.#mono();
    if (res.status === 403 || res.status === 401) return { ok: false, reason: res.json?.code || `HTTP_${res.status}`, terminal: true };
    if (res.status !== 200 || !res.json) return { ok: false, reason: `HTTP_${res.status}` };
    this.#clock.calibrate({ serverTimeMs: Date.parse(res.json.serverTime), sentMono: sent, receivedMono: received });
    if (!res.json.leaseGranted) return { ok: false, reason: res.json.reason || `AUTHORITY_${res.json.state}`, terminal: true };
    this.#state.leaseNotAfter = res.json.leaseNotAfter;
    return { ok: true };
  }

  /** Provisional offline decision. Never returns or stores ACCEPTED. */
  async scan(payload) {
    const s = this.#state;
    if (s.phase !== Phase.READY || !s.authority) return { stored: false, decision: Decision.NO_DECISION, reason: s.reason };
    if (s.role !== 'PRIMARY') return { stored: false, decision: Decision.NO_DECISION, reason: `ROLE_${s.role}` };
    const clock = this.#clock.now();
    const qr = await verifyQr(payload, s.bundle, { nowSec: clock.estimateMs ? clock.estimateMs / 1000 : undefined });
    let verdict = decide({ qr, authority: s.authority, authorityInput: { epoch: s.authority.epoch, eventId: s.authority.eventId }, clock, bundleOk: true });
    const ticketId = qr.claims?.ticketId;
    if (verdict.decision === Decision.PROVISIONAL_ADMIT && s.denied.has(ticketId)) verdict = { decision: Decision.PROVISIONAL_DENY, reason: 'TICKET_VOIDED' };
    const base = { idempotencyKey: this.#uuid(), kind: kindFor(verdict.decision), localDecision: verdict.decision, localReason: String(verdict.reason).slice(0, 40), qrPayload: payload,
      clientCheckinAt: new Date(this.#wall()).toISOString(), ticketId, maxEntries: qr.claims?.maxEntries ?? 1 };
    let stored;
    try { stored = await this.#queue.enqueue(base); } catch (e) {
      if (e.code === 'ENTRIES_EXHAUSTED') { // already admitted locally as many times as the ticket allows: keep the claim as a denial observation
        const d = { ...base, kind: 'OBSERVATION', localDecision: Decision.PROVISIONAL_DENY, localReason: 'LOCAL_DUPLICATE' };
        stored = await this.#queue.enqueue(d); return { stored: true, decision: d.localDecision, reason: d.localReason, seq: stored.seq, provisional: true };
      }
      return { stored: false, decision: Decision.NO_DECISION, reason: e.code || 'QUEUE_FAILED' }; // not durable => no decision may be shown
    }
    return { stored: true, decision: verdict.decision, reason: verdict.reason, seq: stored.seq, provisional: true };
  }

  /** One flush attempt. Nothing is deleted; an item changes state only through its own acknowledgement. */
  async sync() {
    const s = this.#state;
    if (!s.authority) return { sent: 0, reason: 'NO_AUTHORITY' };
    const now = this.#wall();
    let items = await this.#queue.all();
    const ready = [...selectBatch(items, now), ...selectObservations(items, now)].sort((x, y) => x.seq - y.seq).slice(0, BATCH_MAX);
    if (!ready.length) return { sent: 0, reason: 'NOTHING_PENDING' };
    const keys = ready.map((i) => i.idempotencyKey);
    await this.#queue.putAll(ready.map((i) => ({ ...i, state: Item.SENDING })));
    items = await this.#queue.all();
    const body = { batchId: await this.#batchId(ready), designationId: s.authority.designationId, authorityEpoch: s.authority.epoch, closing: false,
      items: ready.map((i) => ({ idempotencyKey: i.idempotencyKey, seq: i.seq, kind: i.kind, localDecision: i.localDecision, localReason: i.localReason, qrPayload: i.qrPayload, clientCheckinAt: i.clientCheckinAt })) };
    let next;
    try {
      const res = await this.#api.sync(body);
      if (res.status === 200) { next = applyResponse(items, keys, res.json, now).items; this.#state.lastSyncError = null; }
      else if (res.status === 403 || res.status === 401) { next = applyBatchRefused(items, keys, res.json?.code || `HTTP_${res.status}`); this.#terminate(res.json?.code || `HTTP_${res.status}`); this.#state.lastSyncError = res.json?.code || `HTTP_${res.status}`; }
      else { next = applyRequestFailure(items, keys, now, `HTTP_${res.status}`); this.#state.lastSyncError = `HTTP_${res.status}`; }
    } catch { next = applyRequestFailure(items, keys, now, 'NETWORK'); this.#state.lastSyncError = 'NETWORK'; }
    await this.#queue.putAll(next.filter((i) => keys.includes(i.idempotencyKey)));
    return { sent: keys.length, reason: this.#state.lastSyncError };
  }

  async #batchId(ready) { // stable for the same set of items, so a retry after a lost response is the same batch
    const h = await sha256hex(ready.map((i) => i.idempotencyKey).join(','));
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`;
  }

  #terminate(reason) {
    this.#state = { ...this.#state, phase: Phase.TERMINATED, reason, notice: { kind: 'AUTHORITY_TERMINATED', reason } };
  }

  #fail(phase, reason) { this.#state = { ...this.#state, phase, reason }; return this.status(); }
}
