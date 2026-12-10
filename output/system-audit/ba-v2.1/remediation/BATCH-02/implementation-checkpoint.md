# BATCH-02 Implementation Checkpoint

## Position

- Active step: `IMPLEMENTATION-01` / WP-01 Current Authority and Cross-service Security.
- `B02-WP01-T01` through `B02-WP01-T04`: implementation complete and backend verification passed.
- `B02-WP01-T05`: pending PostgreSQL-backed cross-service stale-authority regression.
- Do not start `IMPLEMENTATION-02`.
- Baseline remains BA v2.1.1, SHA-256
  `19f3ad2a90a410e93a017c5a9b1d27df50119d44ac776da35e530f23b6a5e401`.

## Implemented

- Identity resolves current status, roles, and email verification from its own
  user repository for `/api/user/me` and `/api/user/admin/**`. LOCKED, missing,
  or malformed subjects fail closed. Logout and verification resend remain
  available for recovery.
- Identity exposes `POST /internal/v1/authority/check`, requiring the verified
  user JWT and a separate shared service credential. It returns only ACTIVE
  status, sorted roles, and email verification; inactive/unknown users receive
  403. Credential comparison is constant-time.
- Ticketing calls Identity for protected user routes using 250ms connect and
  750ms read timeouts, a 64-request concurrency bound, request-scoped
  authorities, and no cache/fallback. Identity 401/403 is preserved; dependency
  failure returns 503 before protected business logic.
- Ticketing uses current email-verification state for reservation and waitlist
  gates. Public catalog listing and device-key check-in do not call Identity;
  private event details resolve current authority only when needed.
- Compose requires `INTERNAL_AUTHORITY_SHARED_SECRET`; `.env.example` contains
  a local-only placeholder. Replace it with a generated high-entropy value for
  any non-demo environment.

## Preserved and changed

- Preserved the existing RS256 issuer/JWKS flow, public Identity routes,
  Ticketing ownership checks, route-specific ADMIN/ORGANIZER rules, public
  catalog, provider callbacks, and device-key check-in authentication.
- Changed Identity security/controller/DTO and Ticketing security/client,
  `AuthenticatedUser`, `ManagementAccess`, event/ticket controllers, application
  properties, Compose environment, and `.env.example`.
- Added targeted tests for the Identity authority filter/controller/HTTP route,
  Ticketing client/filter, current email verification, stale-role denial,
  dependency outage, and unaffected public routes. Updated existing MVC security
  fixtures to provide current-authority responses.
- No migration, application test data schema, or dependency was changed.

## Verification

- BA canonical hash matched the manifest; 70 FR, 277 AC, 60 scoped AC, 77
  detailed test cases. The designed cases remain `NOT_RUN` because full AC
  scenarios have not been executed.
- Identity Service: `.\mvnw.cmd -B -ntp verify` — PASS, 22 tests.
- Ticketing Platform: PASS, 209 tests, including PostgreSQL 16 Testcontainers
  tests. Docker Desktop's Linux engine was selected for this process because
  Testcontainers did not discover the active context by default:

  ```powershell
  $env:DOCKER_HOST='npipe:////./pipe/dockerDesktopLinuxEngine'
  .\mvnw.cmd -B -ntp verify
  ```

- `docker compose --env-file .env.example config --quiet` — PASS.
- Targeted security checks cover current-role replacement, locked-user denial,
  service-credential checks, minimal projection, Ticketing stale-role denial,
  503 outage behavior, public-route independence, and current email verification.
  MVC tests inject synthetic authenticated `Jwt` principals; cryptographic
  signature/expiry validation still uses the existing Resource Server decoder
  and was not separately exercised with a signed compact JWT in this step.
- No application tests, migrations, runtime data, or existing Compose volumes
  were reset. No new dependency or framework was added.
- Implementation coverage exists for AC-IDN-10-02, AC-IDN-11-04,
  AC-IDN-12-03, and AC-PAY-09-02, but their full acceptance scenarios remain
  `NOT_RUN` pending T05 and recorded cross-service evidence.

## Remaining work and exact resume point

- Add and run `B02-WP01-T05`: PostgreSQL-backed cross-service test that commits
  role revocation/account lock in Identity, reuses the old signed JWT against
  Ticketing, and asserts 403 with no payment/business use-case invocation.
- After T05, verify deployment TLS/route isolation and credential rotation,
  and record measured p50/p95/p99 current-authority latency before rollout.
- Resume at `IMPLEMENTATION-01 / B02-WP01-T05`. Keep FR-IDN-11-04,
  FR-IDN-12-03, and FR-PAY-09-02 verification `NOT_RUN` until those complete
  scenarios produce evidence.

## Update 2026-12-10 — Claude handover session (Standard Dataset)

- Baseline hash re-verified (19f3ad2a…e401). Branch `main`, HEAD `05222bc`; all Codex work is uncommitted and preserved. The 22/209-test figures above are stale; Codex later reported Identity 33 / Ticketing 211 (not re-run this session).
- Identity DB at Flyway V5 (V1–V5). Table is `security_event` (singular).
- Standard Identity dataset already existed (120 managed accounts, all Argon2id) and the role/status/verification distribution matched the approved matrix exactly (108 ACTIVE / 12 LOCKED; 98 / 22 verified; ADMIN 10, ORGANIZER 21, USER 114).
- Defect fixed: names were unaccented and emails carried numeric suffixes (e.g. `an.bui115@`). 119 synthetic accounts renamed in one transaction to Vietnamese accented names with the approved email conventions; `events.organizer_id` and `tickets.owner_email/holder_email/holder_name` in Ticketing updated in a transaction (0 stale references). `admin@ticketing.local` untouched; no credentials changed.
- Ticketing fixtures renamed to natural names (3 events, 6 ticket types). The 12 RESERVED tickets expired at 09:19 UTC and there are 0 payment_requests, so reservation/payment fixtures are NOT valid yet.
- `scripts/seed-standard-dataset.ps1` now reads `scripts/standard-dataset-roster.json`; manifest/roster under `output/standard-dataset/`.
- Hazard: 239 unpublished `email-verification-requested` outbox rows in Identity. Starting Identity relays them to Kafka and Ticketing's notification consumer would send via the real SendGrid configured in `.env`. Run Identity with a dead Kafka and Ticketing with a dead MAIL_HOST until these are drained/discarded by decision.
- Local run needs `SPRING_DATASOURCE_PASSWORD`, `SECURITY_INTERNAL_AUTHORITY_SHARED_SECRET` (from `.env`) and `SPRING_FLYWAY_LOCATIONS=classpath:db/migration,classpath:db/dev-seed`.
- Blockers: dataset password (`BATCH02_DATASET_PASSWORD`) is not stored anywhere, so synthetic-account login was not verified positively; only admin login (200), wrong-password (401) and admin list/pagination (120 total, 5 pages of 25) were verified.


## Update 2026-12-10 (session 2) — Dataset finalization, safe runtime, WP-08A

**Independently executed this session (live stack, Identity 8087 / Ticketing 8091 / Web 5173, real PostgreSQL + Kafka):**
- Seeded-account login for all 7 role sets: ACTIVE verified/unverified -> 200 with correct multi-role JWT claims; LOCKED -> 423; `/api/user/me` returns the exact 6 fields (id,email,fullName,roles,status,emailVerified).
- WP-01/T05 live scenarios: ADMIN lookup 200; non-ADMIN (USER owner, ORGANIZER) 403; anonymous 401; stale ADMIN JWT after role revocation 403 (roles restored afterwards); old JWT after account lock 403 on Ticketing and Identity `/me` (account unlocked afterwards); Identity stopped -> protected Ticketing request 503 while public `/api/event` stays 200; payment/ticket/ticket_type snapshot hash unchanged across read-only lookups. Evidence: `output/standard-dataset/wp08a-wp01-live-evidence.json` (its "restore roles" step wrongly re-added ORGANIZER to `trung.phan@…`; corrected via admin API, dataset validated 0 mismatches).
- WP-08A: `/api/admin/payments/by-reservation/{id}` and `/{paymentRequestId}` verified against 8 COMPLETED + 2 FAILED MOCK payments; Web `/admin/payments` lookup returns the record for ADMIN; USER/ORGANIZER see the "no permission" page and issue no admin API calls.
- Identity unit/integration tests re-run: see execution report (result recorded there).

**Historical, NOT re-executed this session (Codex-reported):** Identity 33 / Ticketing 211 tests, frontend 11 unit tests, concurrency races (refresh/verification/reset, last ADMIN, audit rollback), lockout 423/429 behaviour. Obsolete counts 22/209 above are superseded.

**Defects found and fixed:**
1. `IdentityServiceApplication` lacked `@EnableScheduling`, so `OutboxRelayPublisher` never ran (verification/reset events stayed unpublished; present in git history since the start). Added.
2. `SpringDataUserJpaRepository` was missing `import jakarta.persistence.LockModeType` (module did not compile from clean; earlier runs used stale `target/classes`). Added.
3. Ticketing `application.properties` default datasource port 5436 points at the Identity DB; local runs must set `SPRING_DATASOURCE_URL` (5437). Handled in `scripts/start-local.ps1`; property default untouched (shared contract).

**Email safety:** real SendGrid values in the ignored `.env` were commented out (`#DISABLED-FOR-LOCAL-DEV`), `.env` now targets the local SMTP sink `backend/ticketing-platform/scripts/dev-mail-capture.mjs` (127.0.0.1:2525, files in git-ignored `output/dev-mail/`, bodies never logged); payment provider forced to `mock`. All 239 stale `email-verification-requested` outbox rows (all addressed to pre-rename emails, 0 matched a current user) were published through the now-working relay and consumed into the sink only; no row was deleted or hand-marked. Their tokens correspond to the 119 unused EMAIL_VERIFICATION tokens.

**Credentials:** `scripts/seed-standard-dataset.ps1 -Mode init-credentials` (explicit, dev-only) reset exactly 119 managed accounts using the application Argon2id encoder (via `SeedPasswordHasher.java`), revoked their refresh tokens, left `admin@ticketing.local` untouched. `apply` creates only missing accounts and never changes existing ones. Groups: SEED_USER/ORGANIZER/ADMIN_PASSWORD (precedence ADMIN > ORGANIZER > USER) in ignored `.env`; placeholders in `.env.example`.

**Ticketing fixtures:** the 12 expired RESERVED tickets were released by the real `ExpireReservationsJob` (CANCELLED). New via API: 12 reservations by 12 verified ACTIVE USER buyers; 10 paid through MOCK (8 COMPLETED -> 12 ISSUED tickets, 2 FAILED), 2 left RESERVED (expire after 10 min by design). Ledger: `output/standard-dataset/ticketing-fixtures.json`.

## Web Functional Completion and Targeted Regression (session 3)

Status: implementation evidence only. BATCH-02 is NOT declared accepted; final comprehensive E2E not started.

### Defects found by live browser/API tests and fixed
| # | Defect | Fix | Evidence |
|---|---|---|---|
| D1 | `refresh` with an unknown/revoked token returned 400 (spec: 401, FR-IDN-03) | `InvalidRefreshTokenException` -> 401 in `GlobalExceptionHandler`; unit test added | WEB-03/WEB-04 Playwright |
| D2 | `GET /api/user/admin/users/{id}` returned 500 (`SELECT FOR UPDATE` inside a read-only tx from `@Lock` on `findById`) | New non-locking `findByIdForRead` (port/adapter/JPA `@Query`); `getById` uses it; `updateStatus`/`updateRoles` keep the locked load behind the advisory lock; unit test `getByIdUsesNonLockingReadPath` | API 200 + WEB-05 UI dialog test |
| D3 | Identity outbox relay never ran (`@EnableScheduling` missing) | Added to `IdentityServiceApplication` | verification/reset mails delivered to the local sink |
| D4 | Identity did not compile from clean (missing `LockModeType` import) | import added | `clean verify` |
| D5 | Verify-email page showed failure on a valid link (StrictMode double call) | one call per token (`useRef` guard) | WEB-02 |
| D6 | `minLength=8` on reset form used UTF-16 length, contradicting the 8..128 code-point rule | removed native minLength | WEB-03 |
| D7 | Profile showed fabricated defaults (join date, sample email, `emailVerified ?? true`) | removed | WEB-04 |
| D8 | Logout never revoked the server session: `/api/user/logout` is authenticated but the client sent `skipAuth` | send captured access token (`accessToken` option); if it is expired, rotate once then revoke; failure shows a truthful notice on /login | WEB-04 logout tests, `activeRefreshTokens = 0` |
| D9 | In-flight refresh finishing after logout/cross-tab sign-out resurrected the session or orphaned a server session | epoch/refresh-token guard in `axiosClient.refreshTokens`; orphan revoked with the rotated access token | WEB-04 in-flight + multi-tab tests |
| D10 | Login notice consumed twice (StrictMode + SPA redirect then reload) | not consumed on mount; cleared on submit | WEB-04 logout-failure test |
| D11 | Identity errors rendered as generic text | `utils/identityErrors.js` (Vietnamese 400/401/403/404/409/423/429+Retry-After/503) | WEB-01..06 |

### Cross-batch stale-authority addendum (live, `evidence/stale-authority-live.json`, 18/18 PASS)
Trace: JWT -> `BearerTokenAuthenticationFilter` -> `CurrentAuthorityFilter` (replaces authorities with Identity's current roles; fail-closed) -> URL rules -> `AuthenticatedUser`/`ManagementAccess.assertCanManage` (uses the replaced authentication) -> use cases. `canManageWithCurrentAuthority` is only used on public GET routes outside the filter and resolves authority itself. **No bypass found; no production change made.**
Live results for POST `/api/event`, PATCH `/api/event/{id}`, POST `/api/event/{id}/ticket-types` with previously issued JWTs: ADMIN revoked 403 x3; ORGANIZER-owner revoked 403 x3; account LOCKED 403 x3; Identity down 503 x3 (Identity process stopped and restarted by me); events/ticket_types snapshot hash unchanged in every rejected case. Legitimate: current ADMIN 200/201, owner ORGANIZER 201/200, non-owner ORGANIZER 404 (existence hidden by design, no mutation).
Regression added: `CatalogWriteStaleAuthorityTest` (5 tests; authority client returns roles different from JWT claims; real `ManagementAccess`).
Money: ADMIN payment lookup renders `amountCents/100` VND exactly like Checkout/EventDetail; `priceCents` untouched, no new unit, no migration.

### Payment email-verification gate (FR-PAY-01) - FINDING, not changed
`POST /api/payment/requests` has no email-verified check (only reservation, waitlist enforce `ticketing.require-verified-email`); `CreatePaymentRequestApplicationService` has none. ACTIVE is enforced by CurrentAuthority. FR-PAY-01 is outside BATCH-02 scope (BATCH-02 owns FR-PAY-09 only) and changing it alters a shared contract -> **needs Tech Lead decision**. Not claimed as verified.

### Final gates (this session)
Identity `clean verify`: 35 tests, 0 failures (was 33). Ticketing `clean verify`: 216 tests, 0 failures (was 211; +5). Frontend: `npm run lint` clean, `test:unit` 11/11, `build` OK. Targeted Playwright (`playwright.batch02.config.mjs`): 26/26 passed. BA validator: PASS_WITH_SKIPS (jsonschema missing), requirements SHA-256 unchanged. `docker compose --env-file .env.example config --quiet`: OK.
Dataset after tests: QA accounts deleted (14), `seed-standard-dataset.ps1 -Mode validate` -> 0 problems; 120 users, 108 ACTIVE, 12 LOCKED, 98 verified.

### Remaining (next phase)
PostgreSQL application-level regression: concurrent token use, refresh revocation races, admin audit rollback, last-ACTIVE-ADMIN (needs isolated DB), throttle recovery/429 on forgot/resend with default limit (local `.env` uses 30). Admin list rows still show "Tham gia —" (createdAt not in API). FR-PAY-01 gate decision above.

## PostgreSQL application-level regression and WEB-08 (session 4)

Method (no new dependency; Identity has no Testcontainers): `scripts/qa-isolated-identity.ps1 -Action up|down` starts a disposable Identity on :8097 against a temporary database `identity_qa_iso` inside the existing identity PostgreSQL container (real default throttle 5/route/IP, 8s window, no dev-seed). `down` stops only that process and drops the database (done; verified absent). Main DB and the 120 seeded accounts untouched. Spec: `frontend/tests/batch02-pg-isolated.live.spec.mjs` (`RUN_LIVE_TESTS=1 RUN_ISOLATED_TESTS=1`), DB assertions via psql.

| Scenario | FR/AC | Result |
|---|---|---|
| Last ACTIVE ADMIN: lock/demote -> 409; status, roles, audit count, sessions unchanged; allowed once a 2nd ADMIN exists; audit row actor/action/before>after | AC-IDN-11/12 | PASS |
| Concurrent mutual lock of the only two ADMINs: exactly one 200, other 403/409, ACTIVE ADMIN count never 0 (advisory lock) | FR-IDN-12 | PASS |
| Lock revokes all refresh tokens (2 -> 0), refresh 401, login 423; role change keeps sessions; invalid status 400 / unknown id 404 write no audit | AC-IDN-10..12 | PASS |
| 6 concurrent refreshes of one token: exactly 1x200, 5x401, one active token, 2 rows | AC-IDN-03 | PASS |
| Concurrent single-use verification and reset tokens (1 success, 3x400); reset revokes sessions; old password 401, new 200 | AC-IDN-05/08 | PASS |
| Final ACTIVE ADMIN, 5 wrong passwords: 429 + Retry-After (<=900s), stays ACTIVE, expiry not extended by later attempts (even right password -> 429), existing session still refreshes, login works after expiry (expiry simulated by SQL in the disposable DB) | AC-IDN-02-06/07 | PASS |
| IP throttle register/forgot/resend: 6th request 429, other route unaffected, recovers after window. Note: this filter's 429 carries no Retry-After (only the final-ADMIN login throttle requires it per BA) | NFR/FR-IDN-01/06/08 | PASS |

Not covered (still open): admin-audit rollback on a forced DB failure mid-transaction (needs fault injection; not practical without new tooling); multi-instance behaviour of the in-memory IP limiter.

### WEB-08 (`batch02-web08.live.spec.mjs`, 11 tests, PASS)
Auth pages at 375/768/1366: no page-level horizontal overflow, every visible control has an accessible name; profile/admin users/admin payments at three viewports with a 64-char email local part and 120-char name; keyboard-only login; double-click sends exactly one register and one login request; direct URL/reload, anonymous redirect, unknown route, USER sees no-permission on admin pages; admin list empty-result state and 503 error alert; server 500/network failure shows Vietnamese text without leaking exception details.
Defect found and fixed: Profile overflowed horizontally on mobile with a long email (added `min-w-0 break-all/break-words`, gap) - `ProfilePage/Profile.jsx`.

### Gates after these changes
Full targeted Playwright: 44/44 PASS (26 earlier + 7 PostgreSQL + 11 WEB-08). Frontend lint clean, unit 11/11, build OK. Dataset revalidated: 0 problems, 120 users, QA accounts removed. Backend sources unchanged since the clean builds (Identity 35, Ticketing 216).

## Final verification gate and "Tham gia" column (session 5)

Change: the admin list showed "Tham gia —" because `UserResponse` has no `createdAt` (and must stay the exact six-field FR-IDN-09 projection for `/me` and register). Added `AdminUserResponse` (six fields + `createdAt`) used only by `/api/user/admin/users**` (list, detail, status, roles); no hash/token/failed-login counter. `UserResponseProjectionTest` asserts both projections. `docs/api/identily-service.md` updated. Frontend needed no change (it already rendered `createdAt`). Additive change to an ADMIN-only response; flagged here as a contract change for Tech Lead awareness.

Gate results (all executed): Identity `clean verify` 37 tests PASS (33 -> 35 -> 37); Ticketing `clean verify` 216 PASS (unchanged source since its last clean build); frontend lint clean, unit 11/11, build OK (`npm ci` NOT run: it would delete `node_modules` under the running Vite dev server); Playwright 44/44 PASS (26 live Web + 7 isolated PostgreSQL + 11 WEB-08; new assertions: admin API item keys incl. `createdAt`, every UI row shows "Tham gia dd/mm/yyyy"); BA validator PASS_WITH_SKIPS (jsonschema missing), requirements SHA-256 unchanged; `docker compose --env-file .env.example config --quiet` OK; isolated DB dropped; QA accounts removed; dataset validate 0 problems (120/108/12/98).
Note: `docs/ba/manifest.json` and three BA docs were already modified before this session (not touched by me).

---
## Session 6 — FINAL REMEDIATION & ACCEPTANCE READINESS (2026-12-10)
Trạng thái: **READY FOR ACCEPTANCE REVIEW** (không tuyên bố ACCEPTED; không commit/push; không bắt đầu BATCH-03).

### FINAL-01 Payment gate (GAP-PAY-002) — đã xử lý
- Chặn khởi tạo thanh toán khi email chưa xác minh (403, trước quote/charge/save/outbox); luồng recovery của payment đã tồn tại không bị chặn; ownership được kiểm tra trước. Dùng authority hiện tại (không tin JWT claim cũ). MOCK only, không đổi đơn vị tiền.
- Test: 4 unit + `PaymentInitiationVerificationTest` (MVC) + live `batch02-payment-gate.live.spec.mjs` 3/3 (0 payment row, tickets/ticket_types không đổi, không outbox payment; locked JWT cũ 403; outage Identity → 503).
- Phạm vi: chỉ gate tối thiểu; FR-PAY-01 đầy đủ → BATCH-05.

### FINAL-02 Audit rollback — PASS (PG cô lập `identity_qa_iso`, trigger fault injection; DB đã drop)
Audit insert lỗi → role/status mutation 500, snapshot user/sessions không đổi, không audit row; gỡ trigger → thành công và có audit.

### FINAL-03 Hồi quy bảo mật — PASS (16 test PG cô lập + 11 api-matrix)
Defect thật tìm thấy & sửa: (D12) login giữ outer tx + REQUIRES_NEW → cạn Hikari/500 khi đăng nhập sai đồng thời → bỏ `@Transactional` ở `login`; (D13) OSIV stale EntityManager làm mất đếm lỗi → `entityManager.clear()`; (D14) trùng ACCOUNT_LOCKOUT event → recorder no-op khi đã LOCKED; (D15) client refresh lần 2 khi 401 muộn → `alreadyRefreshed`.

### Rate limiter — rủi ro tồn dư (chấp nhận theo chỉ đạo)
Bộ đếm in-memory theo từng instance, reset khi restart, không enforce toàn cluster. Không dùng Redis. Rate limit phân tán → BATCH-14. 429 do IP-filter không có Retry-After (BA chỉ yêu cầu cho throttle final-ADMIN; có Retry-After).

### FINAL-04 Admin UI — SUPERSEDED by Session 7 (Project Owner decision: createdAt is implemented and kept)
(Bản ghi cũ: ẩn cột "Tham gia" — không còn hiệu lực; xem Session 7.)

### FINAL-05/06 Gate cuối
| Gate | Kết quả |
|---|---|
| Identity `clean verify` | 36 test, 0 fail |
| Ticketing `clean verify` | 224 test, 0 fail |
| Frontend lint / unit / build | sạch / 11/11 / OK (`npm ci` chưa chạy — sẽ xoá node_modules đang dùng) |
| Playwright live (gồm PG cô lập) | 68/68 passed (evidence/playwright-final.json) |
| Stale-authority live | 18/18 |
| BA validator (jsonschema) | 26/26 PASS; SHA-256 requirements không đổi (19f3ad2a…e401) |
| `docker compose config --quiet` | OK |
| Dataset | 120 tài khoản, 0 problem, 108 ACTIVE/12 LOCKED, 98 verified; 0 `@qa.local` còn sót |

### FINAL-07 Traceability (evidence/tc-execution-matrix.csv, ac-execution-matrix.csv; sinh bởi evidence/build_matrix.py từ kết quả thật)
- 13 FR / 60 AC / 77 TC. TC: **PASS 76, DEFERRED 1 (TC-PAY-ADMIN-01, WP-08B→BATCH-05), FAIL 0, NOT_RUN 0, BLOCKED 0**.
- AC: PASS 59, **PARTIAL 1 (AC-PAY-09-01)** do phần lịch sử cảnh báo/disposition thuộc WP-08B.
- Lớp Mobile của TC đa nền tảng: DEFERRED theo CR-SCOPE-001 (không chạy, không đánh PASS).
- Lưu ý trung thực: TC-IDN-AUTH-03 / 12-03 phần outage dựa trên script live thủ công (stale-authority-live.json + probe payment 503), không nằm trong suite Playwright tự động.

### Handoff liên batch
WP-08B → BATCH-05; FR-PAY-01 đầy đủ → BATCH-05; PriceCalculator bundle → BATCH-04; rate limit phân tán → BATCH-14; Current Authority route-policy coverage (F03-19 drift) → BATCH-03 trở đi.

### Git / repo
88 mục thay đổi (61 modified, 27 untracked). Secret scan sạch; `.env`, `output/dev-mail`, `output/local-runtime` bị ignore. **Rủi ro tái lập**: spec/config Playwright mới bị `frontend/.gitignore` (`/tests/*`, `/playwright*.config.*`) và evidence BA bị `*.1` ignore → cần `git add -f` hoặc quyết định Tech Lead; tôi không sửa `.gitignore`.
Đề xuất nhóm commit: (1) identity-service backend + migrations V4/V5 + tests; (2) ticketing payment gate + CatalogWriteStaleAuthority test; (3) frontend auth/session/admin; (4) docs API/BA/QA; (5) scripts (start-local, qa-isolated-identity, standard dataset); (6) Playwright specs/config (force-add); (7) evidence BATCH-02 (force-add).


---
## Session 7 — FINAL CLOSEOUT, REPRODUCIBILITY AND GIT BASELINE PREPARATION (2026-12-10)
Trạng thái đề xuất: **ACCEPTED_WITH_DEFERRED_DEPENDENCIES — chờ phê duyệt của Technical Lead** (không tự tuyên bố; chưa commit/push; chưa bắt đầu BATCH-03).

### 1. createdAt (FINAL-04 correction)
- `users.created_at` đã tồn tại (NOT NULL, V1) → **không cần migration**. Thêm `AdminUserResponse` (6 trường + `createdAt`, ISO 8601 UTC) cho 4 endpoint `/api/user/admin/users**`; `UserResponse` (register, `/me`) giữ đúng 6 trường.
- Web: cột "Tham gia" trong danh sách admin + "Ngày tham gia" trong chi tiết, định dạng dd/MM/yyyy theo Asia/Ho_Chi_Minh (`frontend/src/utils/accountDate.js`); thiếu/không hợp lệ → "—", không bịa ngày.
- Test: `UserResponseProjectionTest` (2), `accountDate.test.mjs` (2), live `batch02-created-at.live.spec.mjs` (3: giá trị khớp DB cho mọi dòng; bất biến qua grant/revoke role, lock/unlock, verify email, reset password; 401/403 không lộ `createdAt`; UI khớp API). Hai assertion cũ (ẩn createdAt) trong `batch02-session-admin` đã cập nhật theo hợp đồng cuối.
- Dữ liệu hiện có: 120 tài khoản đều mang `created_at` thật trong DB (admin 28/10/2026, dataset 10/12/2026); không ghi đè/backfill.
- Doc: `docs/api/identily-service.md` (UserResponse vs AdminUserResponse).

### 2. Execution matrix integrity
`evidence/build_matrix.py` viết lại: mặc định NOT_RUN; PASS chỉ khi mọi evidence được ánh xạ tồn tại và đã passed trong báo cáo Playwright/surefire (hoặc file manual-live tồn tại) **và** test tự nhận diện TC/AC trong tiêu đề (khai triển dải "10-03 / 11-02") hoặc có ghi chú assertion tường minh; thiếu/skip/fail/không có lý do → FAIL; DEFERRED chỉ khi khai báo. Kiểm tra ID FR/AC/TC với `requirements-traceability.csv` và `test-cases.csv`; sinh thêm `fr-execution-summary.csv`, `reverse-traceability.csv`, `execution-summary.json` (kèm SHA-256 các báo cáo).
Phát hiện khi rà soát: (a) AC-PAY-09-01 yêu cầu FREE/MOCK/VNPAY nhưng live chỉ chạy MOCK (+ unit FREE/MOCK) → PARTIAL ngoài lý do WP-08B; (b) TC-PAY-09-02/03 được bổ sung bằng `AdminPaymentControllerTest` (403 non-admin, 404/400); (c) 2 ánh xạ thiếu ghi chú bị trình kiểm tra đánh FAIL rồi được bổ sung ghi chú.
**Kết quả cuối**: 13 FR / 60 AC / 77 TC — TC: PASS 76, DEFERRED 1 (TC-PAY-ADMIN-01, WP-08B→BATCH-05), FAIL 0, NOT_RUN 0, BLOCKED 0, OUT_OF_SCOPE 0. AC: PASS 59, PARTIAL 1 (AC-PAY-09-01). FR: 12 PASS, 1 PARTIAL (FR-PAY-09). Lớp Mobile của TC đa nền tảng: DEFERRED (CR-SCOPE-001), không chạy.
Playwright: 71 test duy nhất, 71 passed (68 của lần chạy cuối + 3 createdAt; `playwright-closeout.json` — 32 test của created-at/session-admin/web08 — ghi đè kết quả cũ của 2 test có assertion đã đổi). 18 test không gắn TC BA nào (hồi quy defect/UX/responsive/payment-gate) được đánh dấu SUPPLEMENTARY.
Maven (surefire): Identity 38/0 lỗi, Ticketing 224/0 lỗi.

### 3. Screenshots
`evidence/screenshots/`: 25 PNG (1440x900 desktop; 768x1024 tablet và 375x812 mobile cho SS02-18/19/20), `screenshot-manifest.json`, `index.html` (gallery cục bộ). Chụp bằng Playwright từ app Web đang chạy trên dữ liệu dev; chỉ chụp pixel trang (không storage/JWT; mỗi ảnh được kiểm tra không có chuỗi JWT). Số liệu tổng (122…) trong ảnh có thể gồm tài khoản `@qa.local` tạm thời, đã xóa sau khi chụp; dataset 120 được validate lại. Spec: `batch02-screenshots.live.spec.mjs` (opt-in `RUN_SCREENSHOTS=1`).

### 4. Reproducibility
- Bản sao sạch của `frontend/` (không node_modules) ngoài repo: `npm ci` (216 packages, exit 0) + lint 0 + unit 13/13 + build OK. Không chạy `npm ci` trong thư mục thật để không phá Vite đang chạy (bằng chứng tương đương).
- Identity `clean verify` 38/0; Ticketing không đổi nguồn kể từ lần verify 224/0 (không có thay đổi vật chất → tái sử dụng).
- BA validator 26/26 PASS; SHA-256 requirements `19f3ad2a…e401` không đổi; `docs/ba/validation-report.json` giữ nguyên; `docker compose --env-file .env.example config --quiet` OK.
- Dataset: 120 tài khoản (108 ACTIVE / 12 LOCKED / 98 verified; ADMIN 10, ORGANIZER 21, USER 114), 0 problem, 0 `@qa.local`, 0 event `qa-%`.

### 5. Git ignore (thu hẹp, đã kiểm tra bằng git check-ignore)
`frontend/.gitignore`: bỏ ignore `playwright.batch02.config.mjs`, `tests/batch02-*.live.spec.mjs`, `tests/accountDate.test.mjs`, `tests/helpers/`. `.gitignore` gốc: `*.1` chặn thư mục `ba-v2.1` → chỉ mở chuỗi `output/system-audit/ba-v2.1/remediation/BATCH-02/` (BATCH khác vẫn ignore); `*.zip`, `*.trace`, `raw/`, `*.eml` trong BATCH-02 và `.env`, `*.pem`, `*.log`, `node_modules`, `target/`, `output/dev-mail/`, `output/local-runtime/`, `frontend/tmp`, `test-results` vẫn bị ignore. Không dùng force-add.

### 6. Rủi ro/ghi chú còn lại cho Technical Lead
- `backend/identity-service/pom.xml` thêm `org.bouncycastle:bcprov-jdk18on:1.78.1` (Argon2id) — AGENTS.md yêu cầu phê duyệt dependency mới.
- `output/standard-dataset/` (roster/fixtures: email dev + ID, không có credential) đang là untracked; quyết định có commit hay giữ cục bộ.
- Cơ chế rate limit/ghi chú handoff giữ nguyên như Session 6.

### 7. Handoff liên batch (không triển khai)
WP-08B (lịch sử/cảnh báo payment) → BATCH-05 · FR-PAY-01 đầy đủ → BATCH-05 · lỗi phân bổ PriceCalculator (bundle) → BATCH-04 · rate limit IP phân tán → BATCH-14 · Current Authority route-policy drift (F03-19) → BATCH-03 trở đi.

### 8. Danh mục commit đề xuất
Xem `git-commit-inventory.md` (6 nhóm, chưa stage/commit).

---
## Session 8 — APPROVED ACCEPTANCE AND GIT BASELINE FINALIZATION (2026-12-10)
Technical Lead decision: **ACCEPTED_WITH_DEFERRED_DEPENDENCIES** (WEB_FIRST, BA 2.1.1, CR-SCOPE-001; WP-01…07 + WP-08A accepted; WP-08B deferred). Formal record: `acceptance-record.md`. Push NOT authorized; BATCH-03 NOT started.

### Dependency-security decision (Bouncy Castle)
- Inspected: Java 21.0.1; Spring Boot 3.3.10 (parent); `mvn dependency:tree` shows `bcprov-jdk18on` as the only Bouncy Castle artifact, declared directly in `backend/identity-service/pom.xml` (used through Spring Security's `Argon2PasswordEncoder`; no direct BC imports). 1.78.1 had many published advisories (scanner reports list 27 findings for 1.78.1; fixes spread across 1.79–1.87). Maven Central latest = **1.87**.
- Decision: upgrade `1.78.1 → 1.87` (compile scope, no other library touched; license unchanged — Bouncy Castle MIT-style). Argon2id parameters and hashes untouched; no password reset.
- Evidence: Identity `clean verify` 38 tests / 0 failures with 1.87 (`output/local-runtime/identity-verify3.log`); Identity restarted on the new build; live `playwright-dependency.json` 23/23 passed: 15 existing dataset Argon2id hashes verify (wrong password 401), new hashes are Argon2id, 8/128 code points accepted and 7/129 rejected with Unicode round-trip, raw legacy BCrypt logs in then migrates to Argon2id on successful login (wrong password never migrates), reset after migration works, plus the full auth (9) and api-matrix (11) specs. Dataset re-validated once afterwards: 120 accounts, 0 problems, 108/12/98, 0 `@qa.local`.
- Residual: advisory data come from third-party trackers (no single official Bouncy Castle advisory page was retrieved); re-check against the official release notes before production.

### Standard Dataset Git policy applied
Tracked: `backend/identity-service/scripts/{standard-dataset-roster.json, seed-standard-dataset.ps1, SeedPasswordHasher.java}`. Local-only (ignored via `/output/standard-dataset/`): duplicate `roster.json`, `identity-manifest.json`, `ticketing-fixtures.json` (runtime IDs; the Playwright payment specs read it, regenerate with the ticketing fixture step). Sanitized WP-08A live evidence copied to `evidence/wp08a-live-evidence.json`.

### Screenshot
One additional representative capture over the stable 120-account dataset (`SS02-09-admin-user-list-stable-120-desktop.png`, "Tham gia" visible, total 120, no QA accounts); manifest/gallery updated. 26 PNG ≈ 6 MB, each ≤ 600 KB; reviewed for sensitive data (masked password fields only; no tokens).

### Git ignore tightened
BATCH-02 evidence is now an allow-list (md/json at top level; csv/json/build_matrix.py in evidence; png/manifest/index.html in screenshots); raw traces, logs, dumps, zips, eml, unknown files stay ignored; other BATCH folders remain ignored.
