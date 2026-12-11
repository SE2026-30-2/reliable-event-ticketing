# BATCH-03 — Acceptance Record

Written for: Technical Lead, Project Owner and the BATCH-04 implementer.

**Status: ACCEPTED_WITH_DEFERRED_DEPENDENCIES.**
The Project Owner confirmed, in the finalization session, actual rights to use the 60 selected banner images. No approval timestamp or signature is recorded here.

## 1. Technical Lead decision
BATCH-03 technical acceptance: APPROVED WITH DEFERRED CROSS-BATCH OBLIGATIONS. BATCH-03 is not reopened. Baseline: `e9d5445012d3259d92dfb43406e5997957799ad8` (tag `batch-02-v1.0`).

## 2. Project Owner confirmation
| Item | Status |
|---|---|
| Rights to use the 60 banner images | CONFIRMED_BY_PROJECT_OWNER (all 60; recorded in the media report and asset manifest) |
| Tool for the 10 unknown-origin images | UNKNOWN_GENERATION_TOOL (owner may leave it) |

## 3. Final counts (not unconditional 148/148)
- TC (148): 145 PASS / 1 PARTIAL (TC-EVT-07-03) / 2 DEFERRED (TC-MON-06 → BATCH-04, TC-CONC-11 → BATCH-06) / 0 FAIL / 0 BLOCKED / 0 NOT_RUN.
- AC (30): 27 PASS, 3 PARTIAL. FR (10): 7 PASS, 3 PARTIAL.
- FR-EVT-10 stays open at cross-batch level until its dependent obligations are completed.

## 4. Findings (30)
25 RESOLVED_VERIFIED, 5 DEFERRED_APPROVED (F03-20, 23, 24, 25, 28). F03-22 and F03-27 are RESOLVED_VERIFIED for BATCH-03 scope. See `docs/qa/batch-03/findings-disposition.csv`.

## 5. Approved cross-batch obligations
XB-16 TC-EVT-07-03 (reserve at 09:59/10:00/12:00, payment of old holds) → BATCH-04. XB-17 TC-CONC-11 → BATCH-06. XB-18 TC-MON-06 (PD-16 allocation) → BATCH-04. XB-19 automated refund execution → BATCH-05. XB-20..23 RustFS: load and security evaluation (BATCH-14), image vulnerability scan (BATCH-14/15), object-storage backup/restore and coordinated PostgreSQL+RustFS recovery (BATCH-15), end-to-end recovery verification (BATCH-16). High availability is out of course scope. Source: `docs/design/batch-03/cross-batch-obligations.json`.

## 6. Final regression evidence (accepted, not double counted)
Ticketing 243 unit + 182 IT, 0 failures. Identity 38 (source unchanged). Frontend 27 unit; lint clean; build OK. Playwright regression 114/114, screen13 10/10, BATCH-03 live 29/29. Docker Compose config OK. Dataset validation OK.

## 7. BA reconciliation and validator
`ba-reconciliation.patch` applied (handoff path references only; `docs/ba/codex-handoff` → `docs/ba/ai-handoff`, files byte-identical). `requirements.json` SHA-256 `19f3ad2a90a410e93a017c5a9b1d27df50119d44ac776da35e530f23b6a5e401` unchanged. Validator: 26/26 PASS (re-run again in finalization, see report).

## 8. Storage acceptance
RustFS 1.0.7 pinned to digest `sha256:69bd3c4d8d79b74723bfd68c9fbd9085155d4d4b44a5a136d87502f3075cc68c`; private bucket; V15. No vulnerability scan has been run, which is not evidence the image is secure. See `docs/qa/batch-03/storage-acceptance-report.md`.

## 9. Dataset integrity
120 accounts, 60 events, 60 banners and thumbnails READY, 60 distinct checksums, 0 ownership/image problems.

## 10. Media provenance
30 Gemini, 20 ChatGPT, 10 unknown tool. `sourceSha256` UNAVAILABLE where raw originals are gone. Permission CONFIRMED_BY_PROJECT_OWNER for all 60. See `docs/qa/batch-03/media-provenance-report.md`. If permission cannot be established for an asset, report its seed key and resolve it before publishing that asset to GitHub.

## 11. Lock hierarchy
L0 Waitlist Entry → A Account Advisory (BATCH-04) → G Event Admission Gate → L1 Event → L2 Reservation/Tickets → L5 Payment → L3 TicketType → L4 Coupon. Event is not universally first. No universal deadlock-freedom claim. Docs 04 and 13 corrected.

## 12. BATCH-04 handoff
Baseline = the final BATCH-03 commit (tag `batch-03-v1.0` once created). V14 and V15 are immutable. Keep the Event Admission Gate; take the account advisory lock before G. Reuse `ObjectStoragePort`. Use Standard Dataset v2.0 with isolated `ZZ-E2E` data. Own XB-16 and XB-18, plus reservation/inventory findings F03-20, 23, 24, 25, 28 and financial obligations. Re-run the existing regression suites listed in §6. Details: `docs/design/batch-03/13-Batch04-Locking-Delta.md`.

## 13. Known limitations
No load or vulnerability evidence for RustFS. Catalog filters are not in the URL. Refund execution is not automated (BATCH-05). The 3 PARTIAL AC and 3 PARTIAL FR depend on the obligations above.

## 14. Git finalization decision
Local commits and tag `batch-03-v1.0` are authorized now that media permission is confirmed and the pre-commit audit passed. Commits carry no co-author trailer. Remote push is performed by the Project Owner.
