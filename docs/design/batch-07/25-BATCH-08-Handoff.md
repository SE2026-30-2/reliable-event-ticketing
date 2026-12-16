# 25 - BATCH-08 handoff (nothing of BATCH-08 was started)

Kept for BATCH-08 and deliberately inert in the web scanner: `src/services/checkinStore.js` (IndexedDB `eventhub-checkin`), `checkinCrypto.verifyOffline`, `refreshCertificate`/JWKS usage patterns, `checkinPwa.js`, `public/checkin-sw.js`/`checkin.webmanifest`. Old pending scans stored by the pre-BATCH-07 portal are not read or submitted any more.

Contract points BATCH-08 must honour:
* `POST /api/checkin/batch` is position-preserving with per-item `error` (`CHECKIN_REQUEST_CONFLICT`, `TEMPORARY_FAILURE`); an offline client must treat both as "not confirmed".
* Identity of a scan = `(idempotencyKey, deviceId, SHA-256 of "v1\n"+deviceId+"\n"+qrPayload+"\n"+clientCheckinAt(micros))`; offline replays must keep `clientCheckinAt` byte-stable.
* Global devices: no offline authority (D-15 comment in `TicketUsageAdapter`).
* Server order of checks is fixed (device > event > ticket > window > status > holds > entries); an offline decision may never be shown as ACCEPTED without server confirmation.
* Open obligations that remain BATCH-08 or later: AC-CHK-01-06/07 (offline), FR-CHK-06/07, durable `revoked_by`, broader abuse controls (BATCH-14), historical anomaly cleanup (BATCH-12: 274 + 52 voided rows without a ticket, 8 orphan check-in rows - preserved untouched).
