# BA-11 — Requirements change management and risk register

**BA Baseline v2.0 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định BA được ủy quyền, không phải xác nhận của khách hàng/giảng viên. Implementation UNKNOWN; acceptance NOT_RUN.

## Decision governance
18 policy decisions are closed for this course baseline by delegated BA. No per-policy approval from user required. Future change must use CR; Codex cannot reinterpret requirement to match defective implementation. New external obligations/production financial or legal policies are out of scope and require actual responsible person. Do not invent historical approvals.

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
| Native mobile parity gap | 3 | 3 | 9 | PD-09, UAT-18 |
| SMTP failure | 3 | 2 | 6 | PD-17, CT-08 |
| Docs drift | 4 | 3 | 12 | Stable IDs, canonical records, validation, CR |

## Verification limits / open evidence (not open policy)
- Stakeholder needs: no real interviews; plan in stakeholder map. If future real validation changes policy, CR.
- Actual controller/DTO/DB implementation and test assertions: Codex read-only audit, no conclusion yet.
- Sandbox credentials and physical Android/iOS devices: availability unconfirmed; mark BLOCKED when unavailable.
- Workload/restore targets: BA has chosen targets; execution pending, revise through CR only if empirical constraints justify.
- Provider merchant/real money policy and legal deployment: explicitly outside course scope.
