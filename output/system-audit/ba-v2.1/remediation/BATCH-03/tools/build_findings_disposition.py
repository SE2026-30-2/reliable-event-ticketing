#!/usr/bin/env python3
"""Builds docs/qa/batch-03/findings-disposition.{csv,md} for the 30 original BATCH-03 findings.
Original severity/title come from output/system-audit/ba-v2.1/batches/BATCH-03/findings.json (not modified).
A finding is RESOLVED_VERIFIED only when every verification TC listed is PASS in docs/qa/batch-03/test-execution-results.csv."""
import csv, json, os, sys
R = os.path.abspath(os.path.join(os.path.dirname(__file__), *['..'] * 6))
F = json.load(open(os.path.join(R, 'output/system-audit/ba-v2.1/batches/BATCH-03/findings.json'), encoding='utf-8-sig'))['findings']
res = {r['test_case_id']: r['execution_status'] for r in csv.DictReader(open(os.path.join(R, 'docs/qa/batch-03/test-execution-results.csv'), encoding='utf-8-sig'))}
RV, PR, OP, DF = 'RESOLVED_VERIFIED', 'PARTIALLY_RESOLVED', 'OPEN', 'DEFERRED_APPROVED'
# id: (disposition, root cause, source changes, verification TCs, limitation, owning batch)
D = {
'F03-01': (RV, 'Validation failures raised InvalidEventChangeException (409/500).', 'InvalidEventInputException (400) for input rules; GlobalExceptionHandler mapping', 'TC-EVT-01-02 TC-EVT-06-02 TC-ERR-03 TC-EVT-08-02', '', 'BATCH-03'),
'F03-02': (RV, 'Ticket-type rules missing (window, bundle>quota, name length, silent clamp).', 'TicketTypeApplicationService validation; CreateTicketTypeRequest bounds', 'TC-TYP-01-02 TC-TYP-01-S4 TC-TYP-01-S5 TC-TYP-01-S8', '', 'BATCH-03'),
'F03-03': (RV, 'Ticket types could be created on cancelled/ended events.', 'Lifecycle guard in TicketTypeApplicationService under the event lock', 'TC-TYP-01-S6 TC-CONC-04', '', 'BATCH-03'),
'F03-04': (RV, 'Lifecycle ignored time: ended events stayed visible/editable.', 'Clock-based guards in EventApplicationService; public list predicate endsAt > now; public detail now returns 404 for ended events (found by TC-EVT-04-03 in QA01)', 'TC-EVT-04-03 TC-EVT-02-S1 TC-EVT-03-S3 TC-EVT-06-S3', '', 'BATCH-03'),
'F03-05': (RV, 'Cancel lacked reason/time/actor and idempotent retry.', 'V14 cancel metadata columns; cancel flow in EventApplicationService', 'TC-EVT-03-01 TC-EVT-03-03 TC-EVT-03-S2 TC-EVT-03-S4 TC-EVT-03-S5 TC-DB-05', '', 'BATCH-03'),
'F03-06': (RV, 'No date lock after tickets exist; no Event-first lock.', 'Event admission gate + lockForLifecycle; date lock on any ticket history', 'TC-EVT-06-03 TC-EVT-06-S1 TC-EVT-06-S2 TC-CONC-01 TC-CONC-08', '', 'BATCH-03'),
'F03-07': (RV, 'Lost update between cancel and edit.', 'Exclusive lifecycle lock; event row refreshed after lock', 'TC-CONC-03 TC-CONC-10 TC-CONC-02', '', 'BATCH-03'),
'F03-08': (RV, 'Public catalog not paged server-side.', 'listPublicEventsPage, PageResponse, size clamp; Web uses server paging and URL state', 'TC-EVT-04-01 TC-EVT-04-S2 TC-EVT-04-S4 TC-EVT-08-01 TC-EVT-08-03 TC-WEB-01', '', 'BATCH-03'),
'F03-09': (RV, 'Manage list unpaged, client-filtered, owner match case-sensitive.', 'searchManagePage with lower(organizer_id); idx_events_organizer_lower', 'TC-EVT-05-01 TC-EVT-05-03 TC-EVT-05-S1 TC-EVT-05-S3 TC-EVT-05-S5 TC-DB-07 TC-WEB-04 TC-WEB-05', '', 'BATCH-03'),
'F03-10': (RV, 'Category/status unvalidated.', 'EventCategory enum, controller parsing, DB CHECKs', 'TC-EVT-01-S1 TC-EVT-01-S3 TC-EVT-08-02 TC-EVT-08-S1', '', 'BATCH-03'),
'F03-11': (RV, 'Banner URL scheme unchecked; legacy unsafe banners renderable.', 'normalizeBanner (HTTPS or app path); EventResponse.safeBanner hides legacy values; Web isValidBannerInput/imageUrl', 'TC-EVT-09-S1 TC-EVT-09-S3 TC-EVT-09-S5 TC-EVT-09-03 TC-WEB-11', 'Response sanitising was added during QA01 after TC-EVT-09-S3 failed.', 'BATCH-03'),
'F03-12': (RV, 'Upload protections present but untested.', 'EventImageService/ImageNormalizer tests; CanonicalEventImageIT, CanonicalUploadLimitIT', 'TC-EVT-09-02 TC-ERR-04 TC-EVT-09-S6', 'TC-EVT-09-01 stays PARTIAL: upload answers 200 (canonical text: 201) and the served rendition is image/jpeg (ADR-B03-10 re-encode) - Technical Lead to accept or amend the canonical expectation.', 'BATCH-03'),
'F03-13': (RV, 'Length limits not enforced in code points.', 'checkLength/requireText on code points; Web maxLength 160/200/4000 (QA01)', 'TC-EVT-01-S2 TC-TYP-01-S4 TC-WEB-06', '', 'BATCH-03'),
'F03-14': (RV, 'Write routes trusted the JWT roles instead of current authority.', 'CurrentAuthorityFilter route list + ManagementAccess.canManageWithCurrentAuthority (BATCH-02 dependency satisfied)', 'TC-AUTH-01 TC-AUTH-02 TC-AUTH-03 TC-AUTH-04 TC-AUTH-06 TC-AUTH-07', '', 'BATCH-02 (dependency) / BATCH-03'),
'F03-15': (RV, 'DB lacked constraints.', 'Flyway V14 CHECKs and guard; V15 storage columns', 'TC-DB-01 TC-DB-02 TC-DB-03 TC-DB-04 TC-DB-06 TC-DB-08 TC-DB-09 TC-TYP-01-S8 TC-EVT-07-S2', '', 'BATCH-03'),
'F03-16': (RV, 'Money parsing used Math.round and had no technical bound.', 'Backend StrictWholeNumber + L1 bound; Web toCents strict whole-VND parser (QA01)', 'TC-TYP-01-S1 TC-TYP-01-S3 TC-MON-01 TC-MON-02', 'Money display consistency (TC-MON-05) is a separate presentation check.', 'BATCH-03'),
'F03-17': (RV, 'docs/api/ticketing-platform.md described the pre-batch behaviour.', 'docs/api/ticketing-platform.md updated for events, paging, cancel, banner, images, ticket types (QA01)', 'TC-EVT-04-01', 'Documentation review by the Technical Lead.', 'BATCH-03'),
'F03-18': (RV, 'Missing lifecycle/paging/concurrency/migration tests.', 'EventLifecyclePostgresIT, EventAdmissionContentionIT, MigrationV14GuardIT, CanonicalEventApiIT, CanonicalConcurrencyIT, image/storage ITs', 'TC-REG-01 TC-REG-03', '', 'BATCH-03'),
'F03-19': (RV, 'Hand-written CurrentAuthorityFilter route list could drift.', 'Route-drift test against SecurityConfig', 'TC-AUTH-05', '', 'BATCH-03'),
'F03-20': (DF, 'Holds keep their TTL when sales schedule changes.', 'none in BATCH-03 (schedule stored; hold behaviour belongs to reservations)', 'TC-EVT-07-03', 'Reserve at 09:59/10:00/12:00 and paying an old hold are BATCH-04 reservation behaviour.', 'BATCH-04'),
'F03-21': (RV, 'toLowerCase() without Locale in search.', 'Locale.ROOT in textSpec', 'TC-EVT-04-S3', '', 'BATCH-03'),
'F03-22': (RV, 'Cancel changes status only; reserve/cancel race and cross-domain consequences.', 'Event Admission Gate closes the reserve/cancel/guest/type/waitlist/fulfilment races; payment obligations preserved. Risk-based PostgreSQL matrix (docs/qa/batch-03/concurrency-matrix.md) executed with no deadlock in the tested scenarios (no universal deadlock-freedom claim).', 'TC-CONC-02 TC-CONC-04 TC-CONC-05 TC-CONC-06 TC-CONC-07 TC-FIN-03 TC-FIN-04', 'BATCH-03 scope verified. Remaining cross-batch obligations: refund execution (BATCH-05), ticket-lifecycle and check-in consequences of a cancelled event (BATCH-06/07), transfer-specific comprehensive coverage (TC-CONC-11, BATCH-06).', 'BATCH-03 (lock protocol); BATCH-04/05/06/07 residual'),
'F03-23': (DF, 'PriceCalculator allocates per bundle unit, not per reservation.', 'none (BATCH-04 owns PD-16)', 'TC-MON-06', 'Allocation [5001,5001,5000,5000] is executed and accepted in BATCH-04.', 'BATCH-04'),
'F03-24': (DF, 'InvalidEventChangeException misused for coupon/guest validation.', 'none (not changed by BATCH-03)', 'TC-REG-07', 'Coupon/guest error mapping is owned by BATCH-09; BATCH-03 only proves it was not changed.', 'BATCH-09'),
'F03-25': (DF, 'Orphan images; trigram search (optional enhancement).', 'Orphan cleanup job for unfinished uploads (storage); trigram search not implemented', '', 'Backlog item, not a BATCH-03 acceptance criterion.', 'backlog'),
'F03-26': (RV, 'Missing priceCents silently created a free ticket.', 'Long (nullable) priceCents with @NotNull', 'TC-TYP-01-S1 TC-TYP-01-S2', '', 'BATCH-03'),
'F03-27': (RV, 'Confirm could issue tickets for cancelled events; no financial obligation.', 'Payment guard + REFUND_REQUIRED path (RB-1 minimum protection); late-IPN HTTP integration (CanonicalLateIpnIT) proves no issuance, retained provider identifiers, idempotent repeat, forged/unsigned rejected, and the cancel-vs-IPN race', 'TC-FIN-01 TC-FIN-02 TC-FIN-03 TC-FIN-04', 'BATCH-03 minimum protection verified. Automated provider refund execution and full payment reconciliation remain BATCH-05.', 'BATCH-03 (minimum protection); BATCH-05 residual'),
'F03-28': (DF, 'Check-in does not check event status (partial inspection).', 'none', '', 'Owned by BATCH-07.', 'BATCH-07'),
'F03-29': (RV, 'localDate() truncated seconds, so edit resent a truncated date and got 409.', 'Web buildEventPatch sends only changed fields, compared at form resolution (QA01)', 'TC-EVT-06-S1 TC-WEB-07 TC-WEB-15', '', 'BATCH-03 (Web)'),
'F03-30': (RV, 'NOT VALID constraint on ticket_types broke financial UPDATEs on legacy violating rows.', 'V14 guard stops the migration on violating data instead of leaving NOT VALID constraints', 'TC-DB-06 TC-TYP-01-S8', '', 'BATCH-03'),
}
rows = []
for f in F:
    fid = f['finding_id']
    disp, cause, src, tcs, lim, owner = D[fid]
    tclist = tcs.split()
    bad = [t for t in tclist if res.get(t) != 'PASS']
    if disp == RV and bad:
        disp = PR; lim = (lim + ' ' if lim else '') + 'Verification TCs not yet PASS: ' + ', '.join(f'{t}={res.get(t)}' for t in bad)
    rows.append(dict(finding_id=fid, title=f['title'], original_severity=f['severity'], disposition=disp, root_cause=cause, source_changes=src,
                     verification_tcs=' '.join(tclist), tc_status=' '.join(f'{t}={res.get(t)}' for t in tclist), limitation=lim, owning_batch=owner,
                     evidence='docs/qa/batch-03/test-execution-results.csv; evidence/canonical-api-it-summary.json; evidence/backend-test-summary.json; evidence/playwright-batch03-summary.json'))
out = os.path.join(R, 'docs/qa/batch-03')
with open(os.path.join(out, 'findings-disposition.csv'), 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
from collections import Counter
cnt = Counter(r['disposition'] for r in rows)
md = ['# BATCH-03 - Disposition of the 30 original findings', '', 'Source: output/system-audit/ba-v2.1/batches/BATCH-03/findings.json (unchanged). A finding is RESOLVED_VERIFIED only when every listed verification TC is PASS in test-execution-results.csv.', '',
      '| Disposition | Count |', '|---|---|'] + [f'| {k} | {v} |' for k, v in sorted(cnt.items())] + ['', '| Finding | Sev. | Disposition | Verification TCs | Limitation / owner |', '|---|---|---|---|---|']
for r in rows:
    md.append(f"| {r['finding_id']} | {r['original_severity']} | {r['disposition']} | {r['verification_tcs']} | {(r['limitation'] + ' ').strip()} Owner: {r['owning_batch']} |")
md += ['', '## Supplementary findings found during BATCH-03 verification (tracked separately from the 30)', '',
 '| ID | Area | Finding | Disposition | Evidence |', '|---|---|---|---|---|',
 '| S03-01 | Storage | RustFS image pinned by digest; private bucket; least-privilege app credential (ADR-B03-10) | RESOLVED_VERIFIED | S3StorageAdapterRustFsIT, EventImageStorageIT, scripts/object-storage/provision.ps1 |',
 '| S03-02 | Storage | Upload could leave metadata without objects (or reverse) | RESOLVED_VERIFIED | EventImageStorageIT (compensation, orphan cleanup, restart persistence) |',
 '| W03-01 | Web | `/home` public catalog sat behind the private route | RESOLVED_VERIFIED | batch03-web.live.spec.mjs (anonymous catalog) |',
 '| W03-02 | Web | Absolute http banner returned by upload was rejected by the backend on save | RESOLVED_VERIFIED | relative app path stored; live create/edit flow |',
 '| W03-03 | Web | Cancel dialog did not send the mandatory reason | RESOLVED_VERIFIED | live cancel flow, TC-WEB-08 |',
 '| W03-04 | Web | Catalog state not in URL; wildcard-only search | RESOLVED_VERIFIED | "catalog URL state (QA01)" 6/6 |',
 '| W03-05 | Web | Create form defaulted category to empty; limits 255/5000 instead of PD-18 | RESOLVED_VERIFIED | TC-WEB-06 |',
 '| W03-06 | Web | Legacy BATCH-02 Playwright specs: 7 failures reproduced on the committed baseline | RESOLVED_VERIFIED (stale fixtures corrected; no product defect; owner BATCH-02) | docs/qa/batch-03/legacy-playwright-disposition.md |',
 '| A03-01 | API | Public detail of an ended event returned 200 | RESOLVED_VERIFIED | TC-EVT-04-03 |',
 '| A03-02 | API | PATCH accepted a single sales boundary (canonical: 400) | RESOLVED_VERIFIED | TC-EVT-07-02 |',
 '| A03-03 | API | Legacy unsafe banner exposed by the response | RESOLVED_VERIFIED | TC-EVT-09-S3 |']
open(os.path.join(out, 'findings-disposition.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')
print(dict(cnt))
