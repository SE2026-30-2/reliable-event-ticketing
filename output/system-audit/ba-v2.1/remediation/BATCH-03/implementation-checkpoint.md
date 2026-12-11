# BATCH-03 Implementation Checkpoint

## Position
- Active step: **WP03-00 — Baseline, Design Freeze and Implementation Readiness** (hoàn thành, chờ TL duyệt).
- **Không** bắt đầu WP03-01. Không sửa mã nguồn sản xuất, không thêm migration vào `db/migration`, không seed DB chính.
- Baseline: `main` @ `e9d5445012d3259d92dfb43406e5997957799ad8`, tag `batch-02-v1.0`; BA v2.1.1 hash `19f3ad2a…a5e401`.
- Git: làm trực tiếp trên `main`, không branch/worktree/PR/push/stage/commit (chưa được phép). Các tệp WP03-00 mới là **untracked**.

## Đã làm
- Xác minh baseline Git, hash BA, migration V1..V13, tag. Rà delta `05222bc..e9d5445`; cập nhật 30 finding.
- Đóng U-10/U-12 bằng đọc mã; đồ thị khóa L0→L1→L2→L5→L3→L4; thiết kế bảo vệ tài chính tối thiểu; RB-1.
- Tạo tài liệu thiết kế (`docs/design/batch-03`), QA (`docs/qa/batch-03`), kiểm toán và bằng chứng (`output/.../BATCH-03`).
- Validator artifact: xem `evidence/artifact-validation-report.json`.
- Preflight migration trên bản sao cô lập (đã xóa); đọc chỉ-đọc DB chính; V14 nháp chỉ là bản nháp trong `evidence/preflight`.
- Đặc tả Standard Dataset v2.0 (roster 57 event mới / 171 loại vé mới).

## Chưa làm / chờ
- TL: duyệt đóng băng thiết kế; D-16, D-17, D-18, U-14, RB-1; ủy quyền WP03-01.
- Triển khai mã, migration thật, seed dataset, kiểm chứng PostgreSQL (TC-CONC-12), mọi TC (148 NOT_RUN).

## Tiếp theo (khi được ủy quyền)
B03-WP01-T01 → B03-WP02-T01 (song song) → B03-WP03-T01/T02.

## Checkpoint — Stage A, backend WP03-01/02/03 code (2026-12-10)
Status: IN_PROGRESS (nothing staged/committed; main DB NOT migrated).
Done (source, compiled, `mvnw verify` = 224 tests / 0 failures, BUILD SUCCESS, Testcontainers PG16 available):
- Event lifecycle service: 400 vs 409 split (`InvalidEventInputException`), `FOR NO KEY UPDATE` lifecycle lock with refresh,
  idempotent cancel with required reason + metadata, ended/cancelled edit locks, date lock via `existsByEventId`, banner validator
  (`ticketing.catalog.banner.allow-local-http=false`), micros normalization, injected `Clock`.
- Ticket-type creation: L1 `FOR SHARE` first, strict validation (no clamping), 409 on cancelled/ended events, price range guard.
- Lock order L1 -> L2/L3 applied to Reserve, Guest invite, Confirm, new-payment initiation (`lockReservationForNewPayment`).
- RB-1: Confirm on a cancelled event never issues; real capture -> `REFUND_REQUIRED` (conditional UPDATE, non-FREE, amount>0),
  FREE -> reservation released; new quote/payment blocked for cancelled events; `isPayable` false for cancelled events.
- Paged public/manage catalog (legacy array without page/size), category/status filters, strict 400 on bad params, cancel fields in EventResponse.
- Migration V14 file added (from rehearsed draft); applied only by Testcontainers so far.
Not yet done: new TC-level tests (PG concurrency incl. TC-CONC-12, RB-1 integration, migration guard tests, API 400/409 matrix),
D-17 migration evidence set, Stage B, WP03-DS01, WP03-08 Web, screenshots, full BA validation. No TC marked PASS yet.

## Update — cross-batch locking safety (F04-01/03/06)
- Reserve: scalar `findPreviewByTicketTypeId` replaces the pre-lock TicketType entity read; Event SHARE → TicketType FOR UPDATE → eventId re-verified.
- Waitlist `leave`: entry locked first (`findByEntryIdForUpdate`) to match promote order. F04-01 account advisory lock left to BATCH-04.
- `mvnw verify`: 224 tests, 0 failures. PostgreSQL concurrency proof still pending. Delta recorded in `docs/design/batch-03/13-Batch04-Locking-Delta.md`.

## Update — real PostgreSQL 16 tests (2026-12-10)
New `EventLifecyclePostgresIT` (Testcontainers PG16, Flyway V1..V14, ddl-auto=validate): **13/13 PASS** (run with `-Dtest=EventLifecyclePostgresIT`; surefire does not pick `*IT` by default).
Covers: V14 columns/constraints (status, category incl. NULL, window, cancel metadata, price, validity window, name length, zero price allowed);
cancel metadata + idempotent retry; reason validation (blank/null/501/500 code points incl. non-BMP); ended-event edit/cancel/type-create 409;
date lock after tickets; no reserve/guest/type/new-payment after cancel; paged catalog (same predicate for count+data, sort, category, literal wildcard, owner scope, case-insensitive);
cancel-vs-12-reservers race x3 (no ticket created after `cancelled_at`, no deadlock, reservedCount == tickets);
TC-CONC-12; edit lock blocks ticket-type creation; RB-1 (captured MOCK -> REFUND_REQUIRED idempotent, no QR, hold releasable; FREE released not refunded; fulfilled never reclassified).
**TC-CONC-12 finding:** a later FOR SHARE request is NOT queued behind a waiting FOR NO KEY UPDATE in PG16 (it joins the existing shared lockers). The "queued NKU blocks new SHARE" assumption is false; this removes the feared 3-way cycle. Residual risk: cancel can be starved by continuous reservations (it waits for all concurrent SHARE holders). Hierarchy still a candidate for BATCH-04.
Regression ITs: LifecycleIT 5/5, ReservationPaymentFlowIT 4/4, VnpayPaymentFlowIT 4/4, CheckinRecordConcurrencyIT 3/3 PASS.
`PaymentRecoveryIT`: 3 of 6 FAIL (refund endpoint returns 503). **Identical failures on a clean `git archive HEAD` export (baseline e9d5445)** -> pre-existing, not caused by BATCH-03; to be reported as a BATCH-02-era test defect, not fixed here.
Unit/slice suite (`mvnw verify`): 224 pass. Still pending: migration guard-and-fail test on isolated DB, API 400/409 MVC tests, TC-AUTH-06/07, U-14.

## Checkpoint #2 closure work (2026-12-10) — Technical Lead review items
1. **Root cause of the 3 HTTP 503 in `PaymentRecoveryIT`** (pre-existing on baseline e9d5445): the refund route `POST /api/payment/requests/*/refund` is in `CurrentAuthorityFilter.protectedUserRoutes`. The IT mocks only `JwtDecoder`, so the filter called the real `CurrentAuthorityClient`, Identity is not running in that test, and the filter returned its fail-closed 503. Evidence: actual response body `{"status":503,"message":"Current account authority is unavailable"}` (diagnostic print, removed). The refund service was never reached. Hypothesis from the TL brief verified.
2. **Remediation:** test setup only — `@MockBean CurrentAuthorityClient` in `PaymentRecoveryIT` answering like Identity for an ACTIVE account with the JWT's roles (same semantics as `CurrentAuthorityTestConfiguration`). The filter stays active and in the chain. No production change; no financial assertion changed. Result: **`PaymentRecoveryIT` 6/6 PASS**.
3. **Maven IT policy:** surefire (default) does not pick `*IT`; the project had no failsafe. Added narrow profile `integration-tests` (maven-failsafe-plugin, `**/*IT.java`, version managed by Spring Boot parent). Commands: unit/slice = `.\mvnw.cmd -B -ntp verify`; everything = `.\mvnw.cmd -B -ntp verify -Pintegration-tests` (Docker required; set `DOCKER_HOST=npipe:////./pipe/dockerDesktopLinuxEngine` on this machine). Proven run (before the last additions): 224 unit + 37 IT = 0 failures, failsafe reports in `target/failsafe-reports`.
4. **F04-03:** scalar `findPreviewByTicketTypeId`; deterministic PG test `aReserveWaitingOnTheTicketTypeLockSeesTheCommittedCountersAndLosesNoUpdate` PASS (reservedCount 2 == 2 RESERVED tickets, third attempt sold out).
5. **Waitlist `join`:** now Event-first (preview -> `lockShared(event)` -> ticket-type FOR UPDATE -> eventId re-verified -> `isOpenForSales` on the locked event). BA does not explicitly forbid joining a cancelled event's waitlist, but the existing rule "event must be open for sales" is what this enforces race-free. Regression `joiningTheWaitlistRacingACancellationNeverCreatesAnEntryAfterTheCancellation` PASS (3 rounds, 4 joiners each). `giveUp`/`settleOffers` untouched (BATCH-04/09).
6. **Strict numeric input (found by the new MVC matrix):** `priceCents: 10.5` was silently truncated to 10 by Jackson. Fixed locally with `StrictWholeNumber` deserializers on `CreateTicketTypeRequest` (priceCents, quota, maxEntries, bundleSize): fractional, quoted and overflowing numbers are 400. No global Jackson change.
7. **New tests (all PASS):** `EventLifecyclePostgresIT` 18, `MigrationV14GuardIT` 6 (5 guard-and-fail scenarios on isolated DBs + compatible-dataset success/no-op rerun), `EventApiContractTest` 9 (400/409 matrix, paging, strict numbers), `EventAuthorityRoutesTest` 10 (TC-AUTH-05 drift, TC-AUTH-06, TC-AUTH-07/U-14).
8. **U-14 verified:** public PUBLISHED event/list/ticket-types stay readable (200) when Identity is down; anonymous DRAFT/CANCELLED -> 404; owner/admin read of DRAFT/CANCELLED while Identity is down -> 503 (fail closed, no leak); revoked owner -> 404.
9. **RB-1 semantics** documented in `docs/design/batch-03/05-…` (conditions, preserved fields, exactly-once release, BATCH-05 leftovers). Additional PG assertions: payment ids/provider/completedAt preserved, `refundedAt` never set, REFUND_REQUIRED queryable and outside the issuance-recovery query, second release is a no-op, PENDING keeps protecting after cancellation.
10. **TC-CONC-12 / contention (observed on PostgreSQL 16):** a later FOR SHARE joins existing shared holders instead of queueing behind a waiting FOR NO KEY UPDATE. **Genuine cancel starvation reproduced** with 8 concurrent buyer threads: paced (25 ms pause) cancel waited 18.6 s / >8 s / 4.0 s in three runs; saturating (no pause) cancel did not finish within 8 s in every run and finished ~50-150 ms after the load stopped. No deadlock; no ticket created after `cancelled_at`; counters equal persisted tickets. Design docs 04 §6 and ADR-B03-06 updated. No mitigation implemented (per TL instruction) — options in the report for a TL decision.
11. **D-17 evidence written so far:** `evidence/migration/preflight-report.json` (main DB read-only: 3 events/6 types/29 tickets/10 payments; 0 guard violations), `category-backfill-manifest.json` (0 rows affected), `schema-before.json`. Pending (Stage B): backup recoverability proof, `migration-verification.json`, `schema-after.json`, `recovery-plan.md`.


## Checkpoint #3 — Stage A final lock-starvation remediation
- Root cause: shared-lock admission starvation (SHARE joins existing holders, never queues behind waiting NKU); Hikari awaiting 0–1 ⇒ not pool starvation. Baseline cancel did not finish in 30 s (3/3) under 8 continuous buyers.
- Mitigation: per-event advisory gate (shared for participants, exclusive for lifecycle mutators), switch `ticketing.catalog.event-admission-gate`. Cancel 31–62 ms (shared, 8 workers ×5), 72–75 ms (16 workers), steady-state throughput ≈ baseline; exclusive rejected (~50% throughput).
- Additional PG regression (EventAdmissionContentionIT, 12 tests green): cancel vs guest issuance / ticket-type creation / payment initiation / fulfilment (no issue after cancel; captured ⇒ ISSUED or REFUND_REQUIRED), concurrent repeated cancel, rollback releases gate, other event independent.
- Evidence: `evidence/contention/results.jsonl`. Final full verification result: see Checkpoint #3 report (appended after run).
- Final Stage A verification (`clean verify -Pintegration-tests`, after the gate): 243 unit + 60 IT, 0 failures/errors/skipped, BUILD SUCCESS. IT: EventAdmissionContentionIT 12, EventLifecyclePostgresIT 18 (TC-CONC-12 rewritten: a later SHARE now queues behind a waiting cancel), MigrationV14GuardIT 6, PaymentRecoveryIT 6, LifecycleIT 5, ReservationPaymentFlowIT 4, VnpayPaymentFlowIT 4, CheckinRecordConcurrencyIT 3, TicketEmailKafkaIT 2. Main stack (broker, zookeeper, kafka-ui, both PG) intact; Ryuk removes test containers after JVM exit.
- Stage B not started: awaiting report to Technical Lead (main app processes are user/IDE-owned).


## Checkpoint #4 — WP03-ST01 object storage, Standard Dataset v2.0, WP03-08 web completion, Stage C (2026-12-11)
- **Object storage:** RustFS 1.0.7 (image pinned by digest) + AWS SDK v2 `s3` behind `shared.storage.ObjectStoragePort`; metadata migration V15 (BYTEA column retained for LEGACY rows); ADR-B03-10; provider/security/licence evidence in doc 10. Real-storage ITs: `S3StorageAdapterRustFsIT` 10, `EventImageStorageIT` 10, `MigrationV15StorageIT` 2.
- **Main DB:** backup outside the repo, V14 + V15 applied (history 13/14/15 success), counts preserved. A second pre-seed backup was restored into a temporary database and compared **by value** (tickets, payment_requests, the 6 original ticket types, the 3 event ids): identical; temporary DB dropped (`evidence/dataset/idempotency-and-preservation.md`).
- **Standard Dataset v2.0:** 120 accounts + 60 events / 180 ticket types / 60 banners + 60 thumbnails (all READY, 120 objects, 60 distinct checksums), categories 15/10/12/8/10/5, lifecycle 30/12/12/6. Seed script `backend/ticketing-platform/scripts/seed-standard-ticketing-dataset.ps1` (`dry-run|validate|apply`). **Strict idempotency:** after adding no-op detection, a further apply changed nothing — row-content hashes of events, ticket_types, tickets, payment_requests, outbox_events and event_images identical before/after (events has no `updated_at`, no audit table, event updates emit no outbox event).
- **Media sources (honest):** the 60 banners were generated with AI image tools by the Project Owner (ChatGPT image generation and Google Gemini; per-image source in `asset-manifest.json`, mapping in `assets/banner-map.tsv`). Reuse permission must be confirmed by the Project Owner against the tools' terms. No third-party photographs, no hotlinking.
- **Web (WP03-08):** public catalog now server-side search/category/pagination with thumbnail renditions and lazy loading, no external hero image; `/home` made public (the catalog API is public); event detail uses the banner rendition, Vietnam time zone and sales-state label; organizer/admin list uses server-side page/status/category/search; cancel dialog requires a reason; banner upload shows progress and storage-outage feedback; relative `/api/event-images/{id}` path is stored (the backend rejects non-HTTPS absolute URLs — found by the live test); shared `utils/eventPresentation.js` + `EventImage` fallback component.
- **Verification (all executed after the last production change):** Ticketing 243 unit + 82 IT = 325, Identity 38 — 0 failures/errors/skips; frontend lint 0, unit 16/16, build OK; Playwright live 15/15; compose config OK; BA validator PASS with jsonschema (isolated copy of HEAD); artifact validator 41/41; dataset re-validated after the web suite (ZZ-E2E records removed). TC execution matrix: `docs/qa/batch-03/test-execution-results.csv` — **32 PASS / 51 PARTIAL / 65 NOT_RUN of 148** (policy in `tools/build_execution_results.py`; canonical test-cases files unchanged). FR-EVT-10 stays cross-batch; FR-TYP-02 stays BATCH-04/09.
- **Process incident:** two Maven `verify` runs were launched concurrently by mistake; both chains were killed (only processes I started) and one sequential run was executed. App processes (8087, 8091, 5173) were untouched.
- **Known gaps / limitations:** Playwright suites screen13–18/permissions not re-run (TC-REG-05 PARTIAL); catalog `q`/`category` are not kept in the URL (TC-WEB-01 PARTIAL); the working-tree `docs/ba` has `codex-handoff/` deleted and `ai-handoff/` untracked, so the BA validator passes on HEAD but fails on the working tree until reconciled; `docs/ba/` and the mobile app were not modified; final acceptance remains with the Technical Lead.


## WP03-QA01 final closure (2026-12-11) — acceptance-readiness, NOT final acceptance

- **TC results (148):** 145 PASS / 1 PARTIAL (TC-EVT-07-03, approved cross-batch part to BATCH-04) / 2 DEFERRED (TC-MON-06 -> BATCH-04, TC-CONC-11 -> BATCH-06, conditional deferral satisfied) / 0 FAIL / 0 BLOCKED / 0 NOT_RUN. AC 27 PASS + 3 PARTIAL; FR 7 PASS + 3 PARTIAL; FR-EVT-10 stays cross-batch. Findings: 25 RESOLVED_VERIFIED + 5 DEFERRED_APPROVED (F03-22 and F03-27 now RESOLVED_VERIFIED for BATCH-03 scope with residual cross-batch obligations).
- **Production changes in the closure round:** upload `POST /api/manage/event-images` now answers `201 Created` + `Location` (canonical TC-EVT-09-01; JPEG normalisation approved under ADR-B03-10); money presentation is exact to 1/100 VND (`formatCents`; Checkout, PaymentResult, PaymentGateway and management money no longer round).
- **New evidence:** CanonicalLateIpnIT (TC-FIN-02: HTTP IPN after cancel, forged/unsigned rejected, idempotent repeat, race), CanonicalConcurrencyMatrixIT (TC-CONC-07/11), concurrency-matrix.md, storage-acceptance-report.md, media-provenance-report.md, docker-cleanup-report.md, expectation-deltas.md, legacy-playwright-disposition.md, acceptance-matrix.md, git-inventory.md.
- **Regression:** Ticketing `verify -Pintegration-tests` BUILD SUCCESS 425 tests (243 unit + 182 IT), 0 failures; Identity 38 (tree identical to HEAD, reused); frontend lint clean, 27 unit tests, build OK; Playwright regression config 114/114, screen13 10/10, BATCH-03 live 29/29; BA validator 26/26 on the working tree (jsonschema 4.26.0); artifact validator 41/41; compose config OK; dataset VALIDATION OK.
