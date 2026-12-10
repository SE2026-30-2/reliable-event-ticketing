# BA-11 — Requirements change management and risk register

**BA Baseline v2.1.1 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định BA được ủy quyền, không phải xác nhận của khách hàng/giảng viên. Implementation UNKNOWN; acceptance NOT_RUN.

## Decision governance
18 policy decisions are closed for this course baseline by delegated BA. CR-IDN-001 and CR-IDN-002 are approved for BA v2.1.1 under the user's controlled-change authorization; implementation, stakeholder acceptance and UAT remain unverified. Future changes use the CR process; do not reinterpret requirements to match defective implementation. New external obligations/production financial or legal policies remain out of scope and require the responsible person.

## Approved changes in BA v2.1.1

| CR | Affected policy/rules | Scope | Decision |
| --- | --- | --- | --- |
| CR-IDN-001 | PD-08, BRule-025; FR-IDN-02, FR-IDN-11, FR-IDN-12 | Failed-password lockout, final ACTIVE ADMIN availability, transaction serialization and security event semantics | USER/ORGANIZER lock after five consecutive failures; ADMIN locks only if another ACTIVE ADMIN remains; final ADMIN instead receives fixed 15-minute 429 Retry-After password throttle. No extension, new tokens, or attacker-triggered session revocation. Expiry/reset clear failure state deterministically. All ADMIN-count-reducing mutations share the same PostgreSQL guard. Retain request-source limiting and document residual targeted DoS risk. |
| CR-IDN-002 | PD-18, BRule-030; FR-IDN-01, FR-IDN-08 | Password/full-name/email validation and Web/Mobile parity | Password is 8..128 exact Unicode code points, without trim/case conversion/normalization. Trim fullName then count 1..120 code points. Preserve normalized email contract and max 254. Server is authoritative; invalid inputs cause no prohibited mutation. |

Ten stable AC/TC pairs were added; all existing FR and AC IDs remain unchanged.
See [BA v2.1.1 change history](28-v21-Change-History.md) and the canonical
requirements for exact cases.

## Web-first release scope change

**CR-SCOPE-001 — APPROVED — effective 10/12/2026 — scope change for BATCH-02 and subsequent batches.**

The current implementation and acceptance release is Web-first. React Web, Identity Service,
Ticketing Platform, PostgreSQL/Flyway, REST APIs, Docker infrastructure reuse, security,
backend/API/Web testing and system integration are IN_SCOPE. Native Android/iOS and Expo
implementation are DEFERRED. Shared Web/Mobile requirements continue through their Web
implementation; Mobile-only requirements remain deferred and are not marked PASS.

The Native mobile parity risk is changed to a deferred release risk. Android/iOS device
availability is no longer a blocker for Web-first implementation or acceptance. This CR does
not supersede or renumber BA v2.1.1 requirement IDs and does not change `requirements_sha256`.
Only Markdown file hashes change for the scope documentation; the canonical requirements hash
remains unchanged unless canonical `requirements.json` is amended under a separate CR.

## Change request template
CR-ID; date; requester; current requirement/version; problem/evidence; proposed change; affected policy/FR/AC/NFR; impact on DB/API/BE/Web/Mobile/test; alternatives; business risk and migration; BA decision + authority; implementation PR; verification evidence; new version. Maintain stable IDs, mark superseded rather than silently renumbering; regenerate projections and validate.

## Risk register (qualitative BA estimates, not measured probability)
| Risk | Likelihood 1–5 | Impact 1–5 | Score | Mitigation / verification |
| --- | --- | --- | --- | --- |
| Oversell/cap race | 4 | 5 | 20 | PD-01, CT-01/02 |
| Duplicate/lost payment | 3 | 5 | 15 | PD-02/12/13, CT-03/09 |
| Physical duplicate admission offline | 4 | 4 | 16 | PD-04/05, CT-05 |
| Cross-owner/stale role data leakage | 3 | 5 | 15 | PD-08/13/15, CT-06/12 |
| Paid but unissued | 3 | 5 | 15 | PD-17, CT-07 |
| Refund ambiguity/cancel obligations | 3 | 5 | 15 | PD-03/12, UAT-12/16 |
| Native mobile parity gap | 3 | 3 | 9 | Deferred risk: PD-09/UAT-18 remain outside current Web-first release; no native release blocker |
| SMTP failure | 3 | 2 | 6 | PD-17, CT-08 |
| Docs drift | 4 | 3 | 12 | Stable IDs, canonical records, validation, CR |

## Verification limits / open evidence (not open policy)
- Stakeholder needs: no real interviews; plan in stakeholder map. If future real validation changes policy, CR.
- Actual controller/DTO/DB implementation and test assertions: Codex read-only audit, no conclusion yet.
- Sandbox credentials are evidence gates only where an external provider flow is in scope. Physical Android/iOS devices are not blockers for the Web-first release and remain deferred.
- Workload/restore targets: BA has chosen targets; execution pending, revise through CR only if empirical constraints justify.
- Provider merchant/real money policy and legal deployment: explicitly outside course scope.
