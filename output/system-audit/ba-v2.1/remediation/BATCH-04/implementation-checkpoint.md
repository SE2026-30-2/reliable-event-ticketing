# BATCH-04 — Implementation checkpoint

Baseline: `a58dd339e0111b852ec56db91b54e9c43f28ecb4` (`main`, `origin/main` identical). Local tag `batch-03-v1.0` exists but is **not** on the remote (not pushed by the implementation agent).
Working on `main`; nothing staged, committed or pushed. Status below is evidence-only; no acceptance is claimed.

## Stage A — backend / database / pricing / locking / expiry / cancel (isolated PostgreSQL, main DB untouched)

| WP | Scope | Status | Evidence |
|----|-------|--------|----------|
| WP04-00 | Baseline & design freeze | DONE | `docs/design/batch-04/10-ADR-and-Decision-Register.md`, `04-Transaction-and-Lock-Graph.md` |
| WP04-01 | API contract (`GET /api/reservations/{id}`, `POST /api/reservations/{id}/cancel`) | DONE (backend) | `07-API-Contract.md`, `docs/api/ticketing-platform.md`, `BuyerEndpointsSecurityTest`, `CanonicalReservationApiIT` |
| WP04-02 | V16 integrity migration | DONE, verified on isolated PG | `MigrationV16GuardIT` 5/5; read-only preflight `evidence/preflight-v16-main-readonly.txt` (all guards 0). **Not yet applied to main DB (Stage B).** |
| WP04-03 | Atomic reservation + account lock A (`0x0B04_0001`) + D-11 lock timeout | DONE | `Batch04ReservationConcurrencyIT` 14/14, `CanonicalReservationApiIT` TC_RES_04_03 |
| WP04-04 | Pricing PD-16 reservation-wide allocation | DONE | `PriceCalculatorTest`, IT persisted `[5001,5001,5000,5000]` |
| WP04-05 | Expiry & recovery (exclusive boundary, bounded, per item, cancelled-event cleanup) | DONE | `ReservationExpiryServiceTest`, `ExpireReservationsJobTest`, IT cases |
| WP04-06 | Buyer cancellation | DONE | defect found & fixed (stale entity before lock → scalar ownership check) |
| WP04-07 | Payment / coupon / waitlist integration | DONE | `CanonicalLateIpnIT` 2/2 retained; waitlist leave blocked 409 when protected; promotion keeps cap-ineligible entries |
| WP04-QA01 | Canonical QA and final-acceptance closure (QA baseline, findings, account-lock verification, rate-limit IT, live bundle Web, dataset reconciliation, idempotency, validator) | DONE — evidence only, **not** an acceptance | `docs/qa/batch-04/*`, `evidence/*`, `tools/*` |

Decisions implemented: D-09 (DRAFT hidden as 404; supersedes BATCH-03 matrix cell `Reserve × DRAFT = 409` — flagged to TL), D-10, D-11, D-12 (no persisted discount column), D-14, D-15′, D-16, F04-22 cap (physical RESERVED tickets per normalized owner).

### Test evidence (this working tree)
- Unit (default `verify`): 260 tests, 0 failures.
- Full `verify -Pintegration-tests` run #1 (before DRAFT→404 + canonical IT): BUILD SUCCESS.
- `CanonicalReservationApiIT`: 32/32 (TC-RES-01..05, TC-TYP-02 + detail/draft quote).
- **Stage A closure regression (final, after last production change): 260 unit + 233 IT, 0 failures, 0 errors, BUILD SUCCESS** (`verify -Pintegration-tests`, single Maven process). Gate: PASSED.

### Disclosed deviations
1. `CanonicalEventApiIT#TC_EVT_06_S2…` fixture used non-domain ticket status `EXPIRED`; rejected by V16 `chk_tickets_status`. Fixture list changed to real statuses.
2. DRAFT reserve → 404 instead of 409 (D-09 hidden-draft rule).
3. 11th-request/IP/60 s limit (TC-RES-04-03 part) is covered by `RateLimitFilterTest`, not by the HTTP IT (limit raised there).
4. The "251 designed cases" figure could not be re-enumerated from retained context; execution matrix lists only cases actually defined and run.

## Stage B / C — pending
Backup + isolated restore verification, stop of positively identified Ticketing process, V16 via Flyway, restart, React Web live checks, Dataset v3.0 apply/validate/idempotency, broader regressions, validators, documentation.

## Stage B — progress log
- Backup: `pg_dump -Fc` of main `ticketing_platform` taken to a location **outside the repo** (not tracked); restore verified in a throwaway PostgreSQL 16 container (counts events 60 / ticket_types 180 / tickets 29 / payment_requests 10 / flyway rows 15 identical to source); container removed.
- Process ownership: PID 9004 listened on 8091, ran `TicketingPlatformApplication`, classpath = this repo's `backend/ticketing-platform/target/classes`, parent 2092 = Maven launcher. Only that app was stopped (2092 exited with it). Identity (8087) untouched.
- Restart via `scripts/start-local.ps1 -Services ticketing`; Flyway applied **V16** (success). Validated constraints present: `chk_ticket_types_issued_nonneg`, `chk_tickets_status`, `chk_tickets_price`; indexes `idx_tickets_reserved_owner/_expiry/_id`. Ticketing `/actuator/health` UP; Identity health 200.
- No DB dropped/truncated/recreated; no Docker volume deleted.

### Dataset v3.0 (applied through the live API on the main DB after the V16 restart)
- 195 scenarios, final states: PAID=113 (74 ordinary + 29 bundle + 5 low-inventory + 5 sold-out), FREE_CONFIRMED=23, BUYER_CANCELLED=39, EXPIRED_BY_SYSTEM=20 (natural 10-minute TTL released by the scheduler — live expiry evidence).
- v2.0 preserved: 60 events, 60 banners/images, 190 ticket types (180 original + 10 new low-inventory/sold-out types created by the owning organizers, D-13 justification), identity roster untouched.
- Integrity after seeding (read-only SQL): `reserved_count` ≡ RESERVED tickets for every type, 0 oversold types, 0 owners above the 10-ticket cap, 0 negative counters.
- Idempotency: `validate` OK (asserts per-scenario final ticket status and exactly one COMPLETED payment for PAID); a further `apply` changed nothing (row counts identical before/after).
- Seeder defects found and fixed during the run (script only, no platform change): (1) PowerShell unrolled single-row SQL results; (2) StrictMode on optional manifest fields; (3) access token expiry on long runs → refresh + retry once on 401; (4) **`forceOutcome` value `SUCCESS` is not recognised by the MOCK gateway (only `COMPLETED`/`FAILED`), so 11 of 136 payments failed randomly (90 % success rate) while the manifest said PAID** → value corrected, `Pay` now records PAID only when the platform returns COMPLETED, `validate` checks DB truth. The 11 scenarios were re-driven with new reservations; the 11 original reservations remain as honest history (FAILED MOCK payment, tickets CANCELLED). Payments table therefore holds 13 FAILED rows (11 from this seeding + 2 pre-existing v2.0) and 144 COMPLETED.


## WP04-QA01 — closure log (evidence only; BATCH-04 is NOT self-approved)
- **Final regression** (after the last production/test change; single Maven process): `clean verify -Pintegration-tests` = **276 unit + 332 IT, 0 failures, 0 errors, 0 skipped, BUILD SUCCESS**. Frontend: lint clean, unit 27/27, build OK; Playwright mocked buyer 43/43, regression 140 passed / 1 skipped (`auth-login.spec.mjs:132`, needs `AUTH_TEST_EMAIL/PASSWORD`), BATCH-04 live 9/9. Tested source state: `evidence/regression-summary.json`.
- **Production changes in QA01** (disclosed): Guest invite honours waitlist priority (409); fractional `quantity` now 400; quota/price arithmetic hardened (`long`, `MAX_SAFE_CENTS`); Checkout re-reads the reservation after a cancel 409; EventDetail shows physical count/cap and distinguishes cap-429 from rate-limit-429; comment of `Ticket.reservationExpiresAt` corrected; javadoc/doc wording on captured funds vs released inventory corrected.
- **QA inventory**: `docs/qa/batch-04/` (`qa-baseline-reconciliation.md`, `test-cases.*`, traceability, results, backlog, FR/AC matrices, `findings-disposition.*`, `expectation-deltas.md`, `account-lock-path-verification.md`, `batch05-handoff-obligations.md`).
- **Dataset**: `evidence/dataset/dataset-reconciliation.json` (242→245 reservation ids = 195 manifest + 24 BATCH-03 baseline + 11 retried + QA-live cancelled holds); strict idempotency before/after identical (`idempotency-result.json`); the live buyer UI specs leave CANCELLED (never RESERVED) holds of `vuanhnam@mail.local` on real dataset events (15 so far) — disclosed side effect.
- **Docker**: Ryuk exits by itself ~20 s after the Maven JVM ends; no Testcontainers container remains; `techradar-*` untouched.
- Nothing staged, committed or pushed.

## WP04-QA01 — final closure phase (TL FINAL CLOSURE DECISION; BATCH-04 is NOT self-approved)
- **No production source changed after the last full backend run** (`find src/main -newer` the failsafe reports = empty), so the full suite is reused: 276 unit + 332 IT (clean verify). Newly added/modified tests were executed afterwards in one targeted Maven invocation (no clean): `WaitlistPromotionJobTest` 4, `Batch04ClosureIT` 14, `Batch04RoutePolicyIT` 5, `MigrationV16GuardIT` 5 — all pass. Combined reports: 276 unit + 351 IT, 0 failures/errors/skips.
- **Frontend (final)**: lint clean, unit 27/27, build OK, mocked buyer Playwright 47/47, regression config 145/145 (the previously skipped real-backend auth test now runs: `AUTH_TEST_EMAIL/PASSWORD` taken from the git-ignored `.env` admin seed credential, never printed or stored), auth config 8/8.
- **Live**: BATCH-04 12/12 (L-02 MOCK journey, payment-protected hold — hybrid, native cancel dialog); BATCH-03 live 29/29; legacy `live` config 15/15 after correcting two outdated fixture assumptions (registration lands on `/home`; QA accounts with an unverified e-mail cannot buy, so the purchasing actor is a seeded verified buyer); BATCH-02 live: 8 tests hit Identity's 5/min registration limit (HTTP 429) and were re-run individually (8/8), payment-gate 3/3; skipped = 16 isolated-Identity tests (need the isolated Identity instance; Identity source is unchanged) + 8 opt-in screenshot tests.
- **Side effects found and fixed**: a mid-fix run locked the seeded buyer `vuanhnam@mail.local` (wrong password -> lockout, then the legacy spec cleanup locked its "buyer"); restored to ACTIVE through the official admin API, the cleanup now locks only `@example.test` accounts, and every roster status was re-verified against the roster. 12 QA events created by the legacy specs were removed again (QA-prefixed fixtures only); events 60, ticket types 190.
- **WEB04-19** is hybrid evidence (real cancel + reservation state, payment-status read stubbed with `page.route` because online payments are disabled in this runtime).
- **Demo hold utility**: `backend/ticketing-platform/scripts/demo-active-holds.ps1` (dry-run/apply/validate; public APIs only; ordinary/bundle/free + optional cap scenario; transient 10-minute holds). Applied once: 3 holds + 1 orphan from a first failed attempt (script defect: response has no `expiresAt`), all released by the sweeper; recorded as QA-generated.
- **Artifacts regenerated**: 280 cases = 278 PASS, 1 DEFERRED (R03-16 -> BATCH-05), 1 SUPERSEDED (PRC-15); 29 AC = 28 PASS + 1 PASS_WITH_DEFERRED_ASSERTION (AC-RES-03-04); 6 FR = 5 PASS + 1 PASS_WITH_DEFERRED_ASSERTION (FR-RES-03); 34 findings = 27 RESOLVED_VERIFIED + 7 RESOLVED_WITH_LIMITATION + 0 PARTIAL. New docs: `route-policy-matrix.md`, `osiv-mutation-path-audit.md`, `xb16-xb18-assertion-mapping.md`.
- **Validators**: BATCH-04 artifact validator 57/57, BA validator PASS (report restored byte-for-byte from a saved copy), `docker compose --env-file .env.example config --quiet` exit 0.
- Dataset (final): 252 reservation ids = 195 seed + 24 baseline + 11 retried + 22 QA-generated (all CANCELLED, documented in `dataset-reconciliation.json`), 0 unexplained, 0 PENDING payments, 0 ZZ events; 60 events / 190 types / 120 roster accounts (+14 synthetic `@example.test` QA accounts, kept as evidence) / 13 FAILED MOCK payments kept.
- Nothing staged, committed or pushed. BATCH-05 not started.

### Post-closure data clean-up (explicit Project Owner instruction: "xóa đi")
- Removed the **22 QA-generated reservations** (25 tickets, all CANCELLED, no payments, no waitlist links) from the ticketing DB and the **14 synthetic `@example.test` accounts** (with their roles/tokens) from the identity DB, each in one transaction. Seeded business data, the 195-scenario manifest and legitimate history were not touched. A copy of the previous reconciliation is kept outside the repo.
- Final dataset: 230 reservation ids = 195 seed + 24 BATCH-03 baseline + 11 retried; 0 unexplained; tickets 398 (268 ISSUED + 130 CANCELLED); 60 events / 190 types / 120 accounts; counters clean; seeder `validate` OK; artifact validator 57/57. The earlier figures (252 ids, 22 QA, 14 QA accounts) describe the state before this clean-up. The transient demo-hold manifest was removed with them (`demo-active-holds.ps1 -Mode apply` recreates it).
