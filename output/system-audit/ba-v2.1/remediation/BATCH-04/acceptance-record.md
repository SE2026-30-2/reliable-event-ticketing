# BATCH-04 — Acceptance record (Reservation & Inventory)

**Status: ACCEPTED_WITH_DEFERRED_DEPENDENCIES** (technical acceptance by the Technical Lead; granted subject to the finalization checks, all of which passed - see section 13). This is a record of the decision as communicated to the Implementation Agent. No signature or approval timestamp is reproduced here and none was fabricated; the Project Owner publishes the commits and tag personally.

Baseline: BA v2.1.1, CR-SCOPE-001 (WEB_FIRST; Mobile/Expo deferred), canonical requirements hash prefix `19f3ad2a…`. Accepted predecessor commit: `a58dd339e0111b852ec56db91b54e9c43f28ecb4` (tag `batch-03-v1.0`, local only). This batch is tagged `batch-04-v1.0`.

## 1. Technical Lead decision
Technical acceptance APPROVED WITH DEFERRED DEPENDENCIES. Implementation is not reopened; WP04-QA02 is not started; BATCH-05 is not started. The results below must **not** be read as an unconditional 280/280, 29/29 or 6/6 PASS.

## 2. Final test-case / AC / FR disposition
- 280 reconciled TC identifiers (235 DESIGN_RECOVERED + 29 CANONICAL_BA + 16 SUPPLEMENTARY): **278 PASS, 1 DEFERRED, 1 SUPERSEDED_WITH_JUSTIFICATION, 0 FAIL, 0 BLOCKED, 0 PARTIAL, 0 NOT_RUN.**
- R03-16: DEFERRED_APPROVED to BATCH-05 (payment reconciliation; the in-scope half is covered by R03-06/R03-10/R03-15).
- PRC-15: SUPERSEDED_WITH_JUSTIFICATION - obsolete defective production code is not rebuilt; current PD-16 evidence is preserved (PRC-01/03/05, SUP-XB18-01..03, persisted API allocation, real Web).
- 29 AC: **28 PASS + 1 PASS_WITH_DEFERRED_ASSERTION** (AC-RES-03-04). 6 FR: **5 PASS + 1 PASS_WITH_DEFERRED_ASSERTION** (FR-RES-03). An AC is PASS only when its canonical case and every mandatory mapped case passed.
- Original recovered, canonical and supplementary identifiers are preserved; the canonical/design overlap is recorded (`overlaps` column; 23 of 29 canonical cases share an automated test with at least one design case) and overlapping cases are not independent scenarios. Details: `docs/qa/batch-04/qa-baseline-reconciliation.md`, `test-cases.csv/json`, `ac-matrix.csv`, `fr-matrix.csv`.

## 3. Final findings disposition (34 records)
**27 RESOLVED_VERIFIED, 7 RESOLVED_WITH_LIMITATION, 0 PARTIAL.** Limited resolution is not system-level closure. Preserved ownership: F04-08 BATCH-14; F04-20 BATCH-09; F04-21 BATCH-12/14 (all BATCH-04 mutation paths audited, global OSIV untouched); F04-22, F04-23, F04-26 BATCH-05; F04-25 BATCH-14 (route-policy matrix executed for the BATCH-04 endpoints). See `docs/qa/batch-04/findings-disposition.md`, `osiv-mutation-path-audit.md`, `route-policy-matrix.md`.

## 4. Reconciled regression counts
Full Maven verify (single sequential run): 276 unit + 332 integration = 608. Newly added tests executed afterwards in one focused run: 19 (`Batch04ClosureIT` 14, `Batch04RoutePolicyIT` 5); 9 further executions (`WaitlistPromotionJobTest` 4, `MigrationV16GuardIT` 5) repeated tests already in the full run. Combined 276 unit + 351 IT = 627 results, 625 unique identifiers - **not one Maven execution**. Production and configuration fingerprint compatible (`96b2e5f1…01c3a`), so the full result is reused. Frontend: unit 27/27, buyer mocked 47/47, regression 145/145, auth 8/8, BATCH-04 live 12/12, BATCH-03 live 29/29, legacy `live` 15/15; BATCH-02 live 58 PASS + 24 SKIP (16 isolated-Identity, 8 opt-in screenshot tests; rationale in `docs/qa/batch-04/final-reconciliation.md`). Reused vs newly executed evidence is distinguished there.

## 5. V16 migration acceptance
`V16__reservation_inventory_integrity.sql` (forward-only, validated CHECKs, partial indexes, preflight guards) applied to the main database after a verified backup/restore; Flyway history checksum `-892570144` equals the checksum computed from the file; V1-V15 are byte-identical to the accepted baseline; no `NOT VALID`. Guard and data-preservation tests: `MigrationV16GuardIT` (5), ticket/ticket_type row hashes identical before/after.

## 6. Account lock, inventory, PD-16, lifecycle and payment protection
- Account advisory lock namespace `0x0B04_0001` (SHA-256 of the normalised owner), hierarchy L0 waitlist entry -> A account -> G event gate -> L1 -> L2 -> L5 -> L3 -> L4; `lock_timeout` 5 s -> 503 + `Retry-After`. Evidence: `docs/qa/batch-04/account-lock-path-verification.md`, `Batch04ReservationConcurrencyIT`, `Batch04ConcurrencyMatrixIT`.
- Cap = 10 physical RESERVED tickets per normalised owner; exclusive expiry boundary (`now >= expiresAt`); buyer cancel owner-only and idempotent (exactly-once release under concurrency); quota/price arithmetic in `long`/checked math.
- PD-16 reservation-wide allocation (calculator, persisted API, real Web). XB-16 and XB-18 are **CLOSED_VERIFIED** (`docs/qa/batch-04/xb16-xb18-assertion-mapping.md`).
- Payment protection: only PENDING/COMPLETED payments protect a hold; REFUND_REQUIRED releases the hold and the payment obligation is preserved (D-15-prime); RB-1 financial protection preserved.

## 7. Dataset v3.0 (actual final state)
195 seed scenarios (113 PAID, 23 FREE_CONFIRMED, 39 BUYER_CANCELLED, 20 EXPIRED_BY_SYSTEM), 24 baseline, 11 retried: **230 reservation ids, 398 tickets, 157 payments (0 PENDING), 60 events, 190 ticket types, 60 banners**, 13 historical MOCK FAILED payments kept, MOCK amounts are demonstration values, not revenue. The Technical Lead's decision text lists 252 reservation ids / 22 QA-generated holds / 14 QA accounts: those were the figures **before** the Project Owner authorised the removal of the QA-generated holds and accounts; the removal was carried out on that instruction and is documented, with the reason, in `docs/qa/batch-04/final-reconciliation.md` section 3. Not reseeded.

## 8. Identity QA account reconciliation
Actual total 120 accounts = 119 roster entries + built-in `admin@ticketing.local`, all STANDARD_DATASET (108 ACTIVE, 12 LOCKED, matching the roster); the 14 QA_GENERATED `@example.test` accounts no longer exist (removed on the Project Owner's instruction); no privileged QA access remains; audit tables untouched (`admin_user_audit` 527, `security_event` 12). Export: `evidence/dataset/identity-reconciliation.json`. The roster buyer locked by test runs was restored to ACTIVE through the official admin workflow.

## 9. QA fixture cleanup and its limits
Twelve QA event fixtures (nine, then three more) created by the legacy live specs were removed with their dependents; legitimate 60 events and history preserved; orphan checks 0; event identifiers were identified by the run-timestamp name pattern and were not individually recorded before deletion. Four revoked event-less QA global check-in devices remain. See `docs/qa/batch-04/final-reconciliation.md` section 5.

## 10. Demo utility and hybrid Web evidence
`backend/ticketing-platform/scripts/demo-active-holds.ps1` (dry-run/apply/validate, public API only, normal 10-minute TTL) is accepted for what was executed: ordinary, bundle and free holds; the optional cap scenario is **not executed** and no cap coverage is claimed. WEB04-19 (payment-protected hold) is **hybrid evidence**: the cancel request and reservation state are real, one payment-status read is intercepted with `page.route` because online payments are disabled in this runtime. It is not fully unmocked E2E. 19 screenshots and the native-dialog evidence (`evidence/dialog-evidence.json`) are preserved.

## 11. Approved future obligations (unchanged ownership)
XB-19 refunds, RB-1, D-15-prime, PENDING recovery, R03-16 and real online-payment verification of WEB04-19: **BATCH-05**. TC-CONC-11: BATCH-06. Remaining waitlist obligations (F04-20): BATCH-09. Global OSIV: BATCH-12. Comprehensive accessibility: BATCH-13/14. Route-policy evaluation, scheduler scalability, distributed rate limiting (and the rate-limit `Clock`, ticket-type quota upper bound observations): BATCH-14. RustFS recovery obligations of BATCH-03 are preserved. Historical BATCH-03 acceptance results and tag are not modified. XB-16 and XB-18 are closed.

## 12. BATCH-05 handoff
`docs/qa/batch-04/batch05-handoff-obligations.md` (obligations, V16, lock namespace and hierarchy, cap and expiry semantics, payment protection, dataset and test inventory). It refers to the commit tagged `batch-04-v1.0` as the accepted BATCH-04 state.

## 13. Finalization checks (all passed)
HEAD and `origin/main` both at `a58dd33` before finalization (0 ahead/behind); canonical BA (`docs/ba`) unchanged; BATCH-03 tracked evidence restored to HEAD after the live regression had regenerated it; `backend/identity-service` and `mobile` unchanged; V1-V15 unchanged, V16 checksum matches Flyway; `git diff --check` clean; secret/token/key scan of all changed and untracked files: 0 hits; no build output or raw logs; BA validator PASS (jsonschema), BATCH-04 artifact validator PASS, `docker compose --env-file .env.example config --quiet` exit 0, read-only dataset validation OK.

## 14. Git finalization decision
Local staging and local commits authorised by the Technical Lead on `main` (no branch, worktree, push, force-push or pull request); explicit paths only; commit messages carry no co-author trailer (Project Owner instruction). Annotated tag `batch-04-v1.0` is created locally after the working tree is clean. The Project Owner publishes commits and tags (`batch-03-v1.0` is also still unpublished).
