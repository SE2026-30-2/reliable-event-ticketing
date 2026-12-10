# BATCH-02 audit artifact corrections

This correction record supplements, and does not replace, the completed implementation audit or its evidence.

## Baseline and repository context

- Branch: `main`; HEAD: `641bdd8592b9f245e797a012e4dbda94439193e2` (`main` is one commit ahead of `origin/main`).
- BA v2.1 canonical requirements hash recomputed as `83b2cc41bb31cf6fa692f948132fdb2c2b8c0b655f1f940b4bac75ecc1081657`, matching `manifest.json`.
- Read-only package integrity check matched all 59 manifest-listed file hashes; 61 files exist including `manifest.json` and generated `validation-report.json`. No mismatch. The validator was not run because it rewrites the tracked working-tree validation report.
- The worktree already contained extensive uncommitted BA v2.1 changes under `docs/ba/` and untracked `docs/ba/28-v21-Change-History.md`. These are user changes and were preserved.
- `backend/ticketing-platform/.jqwik-database` is an existing, 4-byte untracked file created by the earlier focused Maven run. It is recorded and preserved; no delete was attempted in this design pass.

## Corrections

### AR-016 — backlog coverage

Added missing recommendation-only entries for GAP-IDN-005..009 to `implementation-backlog.csv`. The file now has one row for each of the 14 BATCH-02 findings. Prior audit findings and verification results were not changed.

### AR-017 — malformed QA matrix records

Repaired the QA rows for FR-IDN-08, FR-IDN-10, FR-IDN-11, FR-IDN-12, and FR-PAY-09 using correctly quoted CSV fields. The rows retain their original implementation and verification classifications, source commit, observations, linked ACs/findings, and recommendations. They now parse as 20 columns, with finding IDs, confidence, reason, and recommended action in their correct columns.

A final structural parse found that the FR-PAY-09 QA record had one omitted
`test_methods` cell and therefore only 19 CSV fields despite appearing quoted.
Restored the five existing test method names in that field, retained the
execution observation in `evidence_references`, and rechecked all 30 matrix
rows across the five repaired requirements as 20-column records.

### AR-018 — API inventory completeness

Rebuilt `api-inventory.csv` with standard CSV quoting and 15 endpoint records covering all 13 scoped requirements:

- Identity: register, login, refresh, logout, email verify, verification resend, password forgot, password reset, self-profile, admin user list, admin user detail, admin status update, admin role update.
- Payment: ADMIN lookup by payment ID and by reservation ID.

This is endpoint inventory only; routes outside BATCH-02 scope were not added.

### AR-019 — generated artifact list

Removed duplicate paths from the historical BATCH-02 `progress.json.generated_artifacts` list while preserving every distinct artifact reference. Added this correction record to the unique list.

### AR-020 — working-tree baseline and commit recommendation

The BA v2.1 package is currently uncommitted on `main`. Do not commit it from this audit. Recommended future workflow: create a dedicated documentation branch from the agreed mainline, review the complete BA v2.1 diff as one baseline unit, verify all manifest hashes and the validator report, stage only the intended `docs/ba/` baseline files, and submit one focused pull request. Keep remediation/audit output, `.jqwik-database`, local configuration, and secrets out of the baseline commit.

### AR-021 — runtime and test environment

- Local Node is `v20.20.1`; CI pins Node.js 22 for frontend and mobile jobs. Do not run the JS checks until using Node 22; this audit did not install or upgrade Node.
- CI uses Temurin Java 21 and the repository Maven wrappers for both backend services.
- Frontend CI uses `npm ci`, `npm audit --omit=dev`, lint, unit tests, and build. Mobile CI uses Node 22, `npm ci`, lint, typecheck, Playwright Chromium browser tests, and Expo export.
- Ticketing smoke context uses H2; PostgreSQL integration tests use the existing Testcontainers/PostgreSQL 16 convention. Last-ADMIN and token race tests must use isolated PostgreSQL, not Mockito-only concurrency simulations. Keep any Kafka dependencies isolated to tests that need them. Do not reset developer databases or Compose volumes.

### AR-022 — generated jqwik file

Recorded `backend/ticketing-platform/.jqwik-database` in remediation progress and this document as a test-generated artifact. It is left in place and is not part of the BA baseline or design deliverables.
