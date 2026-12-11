#!/usr/bin/env python3
"""Builds docs/qa/batch-03/test-execution-results.csv from the 148 canonical TCs.

Policy (honest traceability):
  PASS     - an automated test that was EXECUTED in this batch checks the TC's scenario 1:1 (class#method named in evidence).
  PARTIAL  - automated coverage executed, but the TC's individual steps/data points were not each verified.
  NOT_RUN  - no execution in this batch (also for everything BATCH-02 or earlier produced).
The canonical test-cases.csv/json are NOT modified; automated test methods are never counted as TCs.
"""
import csv, json, os, sys
R = os.path.abspath(os.path.join(os.path.dirname(__file__), *['..'] * 6))
LC = 'EventLifecyclePostgresIT'; AD = 'EventAdmissionContentionIT'; MG = 'MigrationV14GuardIT'
AUTH = 'EventAuthorityRoutesTest'; API = 'EventApiContractTest'; WEB = 'batch03-web.live.spec.mjs'
S = 'evidence/backend-test-summary.json'; P = 'evidence/playwright-batch03-summary.json'

PASS = {
 'TC-CONC-02': (f'{LC}#cancelRacingManyReservationsNeverAdmitsASaleAfterCancellationAndNeverDeadlocks; {AD}', S),
 'TC-CONC-04': (f'{AD}#cancelRacingTicketTypeCreationCreatesNoTypeAfterTheCancellation', S),
 'TC-CONC-05': (f'{AD}#cancelRacingGuestIssuanceAdmitsNoGuestAfterTheCancellation', S),
 'TC-CONC-06': (f'{LC}#joiningTheWaitlistRacingACancellationNeverCreatesAnEntryAfterTheCancellation', S),
 'TC-CONC-09': (f'{AD}#cancelRacingFulfilmentNeverIssuesAfterCancellationAndKeepsEveryCaptureAsAnObligation', S),
 'TC-CONC-10': (f'{AD}#concurrentRepeatedCancellationsAllSucceedAndKeepOneSetOfMetadata', S),
 'TC-CONC-12': (f'{LC}#laterSharedRequestQueuesBehindAWaitingCancelAndNothingDeadlocks; {AD}#sharedGateCancelsUnderSustainedTrafficWithinTheEngineeringTargets', S),
 'TC-AUTH-01': (f'{AUTH}#aRevokedOrganizerOrAdminCannotUseTheManagementRoutes', S),
 'TC-AUTH-02': (f'{AUTH}#aLockedAccountCannotUseTheManagementRoutes', S),
 'TC-AUTH-03': (f'{AUTH}#managementRoutesFailClosedWhenIdentityIsUnavailable', S),
 'TC-AUTH-04': (f'{AUTH}#aRevokedOwnerCanNoLongerReadTheirDraft; #anActiveOwnerReadsTheirDraftAndTheCancelledDetail', S),
 'TC-AUTH-05': (f'{AUTH}#everyRoleBearingSecurityConfigRouteIsCoveredByTheCurrentAuthorityFilter', S),
 'TC-DB-01': (f'{MG}#aCompatibleLegacyDatasetMigratesAndOnlyNullCategoriesAreBackfilled; main DB V13->V14->V15 applied (evidence/migration)', S),
 'TC-DB-02': (f'{MG}#aCompatibleLegacyDatasetMigratesAndOnlyNullCategoriesAreBackfilled', S),
 'TC-DB-03': (f'{MG}#anUnsupportedCategoryStopsTheMigration', S),
 'TC-DB-04': (f'{MG}#anUnsupportedEventStatusStopsTheMigrationWithoutChangingAnything', S),
 'TC-DB-06': (f'{MG}#aNegativeLegacyPriceStopsTheMigrationAndIsNeverRewritten; #anEmptyValidityWindowStopsTheMigrationAndIsNeverRewritten', S),
 'TC-DB-08': (f'{LC}#v14ColumnsAndConstraintsExistAndRejectInvalidRows; evidence/migration/migration-verification.json', S),
 'TC-DB-09': (f'{LC}#v14ColumnsAndConstraintsExistAndRejectInvalidRows', S),
 'TC-FIN-04': (f'{LC}#capturedButUnfulfilledPaymentBecomesARefundObligationWhenTheEventIsCancelled; #aPendingPaymentKeepsProtectingItsHoldAfterTheEventIsCancelled; #aReservationAlreadyFulfilledIsNeverReclassifiedByACancellation', S),
 'TC-FIN-03': (f'{AD}#cancelRacingFulfilmentNeverIssuesAfterCancellationAndKeepsEveryCaptureAsAnObligation', S),
 'TC-REG-01': ('EventApplicationServiceTest (unit suite 243/243 executed)', S),
 'TC-REG-02': ('EventExtrasSecurityTest, ManagementEndpointsSecurityTest, BuyerEndpointsSecurityTest, ' + AUTH + ' (executed, 0 failures)', S),
 'TC-REG-03': ('LifecycleIT, ReservationPaymentFlowIT (executed)', S),
 'TC-REG-04': ('PaymentRecoveryIT, VnpayPaymentFlowIT (executed)', S),
 'TC-REG-06': ('docker compose --env-file .env.example config --quiet -> exit 0', 'evidence/final-verification-summary.json'),
 'TC-ERR-01': (f'{API}#malformedOrUnreadableEventBodiesAre400AndNeverReachTheService', S),
 'TC-ERR-02': (f'{API}#invalidPagingOrFilterParametersAre400', S),
 'TC-EVT-04-S1': (f'{API}#publicListKeepsTheLegacyArrayWithoutPagingParameters', S),
 'TC-EVT-05-S2': (f'{API}#managementListSendsFiltersToTheServiceAndReturnsAPage (array when no paging/filter is covered by the same suite)', S),
 'TC-WEB-10': (f'{WEB} (create with banner upload + preview, replacement gives a new URL, storage outage keeps the form and creates nothing, relative URL stored)', P),
 'TC-WEB-08': (f'{WEB} (cancellation dialog: reason mandatory, confirm disabled until valid, reason stored)', P),
}
PARTIAL = {
 'TC-CONC-01': 'aReserveWaitingOnTheTicketTypeLock... / datesAreLockedOnceAnyTicketExists... (no explicit edit-vs-reserve ordering matrix)',
 'TC-CONC-03': f'{AD} (edit holds the event lock) - cancel vs rename ordering not asserted 1:1',
 'TC-CONC-07': f'{AD} contention matrix covers cancel x {{reserve, guest, type, payment, fulfilment}}; full fixed-seed deadlock matrix incl. edit/waitlist/confirm/transfer not executed',
 'TC-CONC-08': 'edit vs guest issuance not asserted 1:1',
 'TC-CONC-11': 'transfer under NKU lock not asserted',
 'TC-AUTH-06': f'{AUTH}#aRevokedOrganizerOrAdminCannotUseTheManagementRoutes (list + POST covered by route test; per-route matrix not enumerated)',
 'TC-AUTH-07': f'{AUTH}#protectedDraftReadsFailClosedWith503WhenIdentityIsDownAndNeverLeak',
 'TC-DB-12': 'backup restored into an isolated temporary database and compared by value (evidence/dataset/idempotency-and-preservation.md); upgrade rehearsal on a volume copy not repeated',
 'TC-FIN-01': f'{LC}#nothingNewCanBeSoldOrIssuedForACancelledEvent; {AD}#cancelRacingPaymentInitiationStartsNoNewPaymentAfterTheCancellation',
 'TC-FIN-02': f'{LC}#aPendingPaymentKeepsProtectingItsHoldAfterTheEventIsCancelled',
 'TC-EVT-03-01': f'{LC}#cancelRecordsMetadataAndRetryKeepsTheOriginalValues; ' + WEB,
 'TC-EVT-03-03': f'{LC}#cancelRecordsMetadataAndRetryKeepsTheOriginalValues; #anEndedEventCannotBeEditedPublishedOrCancelled',
 'TC-EVT-03-S1': f'{LC}#aReservationAlreadyFulfilledIsNeverReclassifiedByACancellation; #aPendingPaymentKeepsProtectingItsHoldAfterTheEventIsCancelled',
 'TC-EVT-03-S2': f'{LC}#cancelWithoutAValidReasonIs400AndChangesNothing (500/501 code-point boundary not individually checked)',
 'TC-EVT-03-S3': f'{LC}#anEndedEventCannotBeEditedPublishedOrCancelled',
 'TC-EVT-04-01': f'{LC}#pagedCatalogUsesTheSamePredicateForCountAndDataWithStableSort; ' + WEB,
 'TC-EVT-04-02': WEB + ' (anonymous detail of a published event); ' + AUTH,
 'TC-EVT-04-S2': f'{API}#invalidPagingOrFilterParametersAre400; #publicListPagesWithDefaultsAndClampsTheSizeToOneHundred',
 'TC-EVT-04-S4': f'{LC}#pagedCatalogUsesTheSamePredicateForCountAndDataWithStableSort',
 'TC-EVT-04-S5': f'{AUTH}#anActiveOwnerReadsTheirDraftAndTheCancelledDetail; ' + WEB + ' (anonymous cannot read DRAFT/CANCELLED)',
 'TC-EVT-05-01': WEB + ' (organizer list equals owned events); ' + API,
 'TC-EVT-05-03': WEB + ' (admin list; organizer B cannot see or PATCH organizer A event)',
 'TC-EVT-05-S1': WEB + ' (server-side page size 10 requested); ' + API,
 'TC-EVT-05-S3': WEB + ' (status filter requests); ' + API + '#managementListSendsFiltersToTheServiceAndReturnsAPage',
 'TC-EVT-06-03': f'{LC}#datesAreLockedOnceAnyTicketExistsButOtherFieldsStayEditable',
 'TC-EVT-06-S3': f'{LC}#anEndedEventCannotBeEditedPublishedOrCancelled',
 'TC-EVT-08-01': WEB + ' (category filter MUSIC count equals API)',
 'TC-EVT-08-02': f'{API}#invalidPagingOrFilterParametersAre400',
 'TC-EVT-09-01': WEB + ' (JPEG upload via the organizer form, stored and served); EventImageStorageIT',
 'TC-EVT-09-02': WEB + ' (security test: non-image bytes, GIF, 6 MiB rejected); EventImageStorageIT; EventExtrasSecurityTest#storesOnlyDecodedPngOrJpegAndRejectsDisguisedFiles',
 'TC-EVT-09-03': 'EventExtrasSecurityTest#imageUploadRequiresManagementRoleEvenForValidFiles',
 'TC-EVT-09-S2': 'EventApplicationServiceTest (https + uploaded image path accepted)',
 'TC-EVT-09-S6': WEB + ' (anonymous upload -> 401); unknown image id not asserted',
 'TC-EVT-02-01': WEB + ' (publish from the organizer form: status PUBLISHED in DB)',
 'TC-TYP-01-01': WEB + ' (ticket type created through the management UI); seed script created 180 types via the API',
 'TC-TYP-01-02': API + '#ticketTypeBodiesWithMissingNegativeOrMalformedValuesAre400',
 'TC-TYP-01-S1': API + '#ticketTypeBodiesWithMissingNegativeOrMalformedValuesAre400',
 'TC-TYP-01-S2': API + '#zeroPriceIsValidAndServiceOutcomesMapTo400And409',
 'TC-TYP-01-S6': f'{LC}#nothingNewCanBeSoldOrIssuedForACancelledEvent',
 'TC-ERR-03': API + '#aServiceInputRejectionIs400WithTheErrorContractAndALifecycleConflictIs409; #zeroPriceIsValidAndServiceOutcomesMapTo400And409',
 'TC-ERR-04': WEB + ' (6 MiB upload rejected, status code 413 not individually asserted)',
 'TC-MON-05': 'frontend unit + live pages render priceCents/100 (formatVnd unit test; event detail shows 350.000đ)',
 'TC-WEB-01': WEB + ' (pagination 12/page, 3 pages, requests page=0&size=12); q/category in the URL NOT implemented',
 'TC-WEB-02': WEB + ' (search, empty state, error state with retry); loading state not asserted',
 'TC-WEB-03': WEB + ' (anonymous DRAFT/CANCELLED -> 404 API + error page); purchase blocking not asserted',
 'TC-WEB-04': WEB + ' (server-side pagination, real totals); badge counts removed',
 'TC-WEB-05': WEB + ' (status and category filters sent to the server)',
 'TC-WEB-11': 'relative application image path accepted, http/https validation in the form; javascript: rejection not asserted in the browser',
 'TC-WEB-14': WEB + ' (390/768/1440 captured and horizontal overflow asserted for the catalog; 375/1280 not used)',
 'TC-WEB-15': 'tests/eventPresentation.test.mjs (imageUrl/imageSrcSet/salesState/formatVnd/formatDateTime); buildEventPatch/safeImageUrl not present as such',
 'TC-REG-05': 'npm run test:unit 16/16 executed; Playwright screen13-18 and permissions suites NOT re-run in this batch',
}

# ---- CanonicalEventApiIT: one test method per canonical TC (method name starts with the TC id) ----
import re
CS = 'evidence/canonical-api-it-summary.json'
can = json.load(open(os.path.join(R, 'output/system-audit/ba-v2.1/remediation/BATCH-03', CS), encoding='utf-8'))
# Scenarios whose canonical text goes beyond what this IT asserts stay PARTIAL (reason recorded).
CAN_PARTIAL = {
 'TC-EVT-07-03': 'Schedule change keeps existing holds (asserted); reserve at 09:59/10:00/12:00 and paying an old hold in TTL belong to BATCH-04 (reservation) - EventLifecyclePostgresIT / ReservationPaymentFlowIT cover the gate only',
}
EXTRA_EVIDENCE = {
 'TC-EVT-09-01': '; upload answers 201 + Location (canonical); the stored/served rendition is a normalised JPEG under ADR-B03-10 (accepted by the Technical Lead; expectation delta in docs/qa/batch-03/expectation-deltas.md); content validated by decoding',
 'TC-ERR-03': '; every class of the 07-API-Validation-Error-Contract table is asserted: 400/404/409 here, 401 TC_EVT_01_S4, 403/503 TC_AUTH_06, 413 TC_ERR_04 (CanonicalUploadLimitIT)',
 'TC-EVT-09-02': '; live 5 MiB+1 -> 413 at the production limit (batch03-web.live.spec.mjs "security of the image endpoints")',
 'TC-CONC-01': '; plus EventAdmissionContentionIT (admission gate)',
 'TC-EVT-03-01': f'; {LC}#nothingNewCanBeSoldOrIssuedForACancelledEvent (reserve refused after cancel)',
 'TC-EVT-08-03': '; frontend/tests/batch03-web.live.spec.mjs "catalog URL state (QA01)" (page reset to 1 on filter change, server-side filtering, no client filtering) - 6/6 executed',
 'TC-EVT-01-01': '', 
}
for c in can['cases']:
    CAN = c['class']
    mm = re.match(r'^TC_(.+?)_(?=[a-z])', c['method'])
    if not mm or c['status'] != 'PASS':
        continue
    tc = 'TC-' + mm.group(1).replace('_', '-')
    ev = f"{CAN}#{c['method']}" + EXTRA_EVIDENCE.get(tc, '')
    if tc in CAN_PARTIAL:
        PARTIAL[tc] = f"{CAN}#{c['method']}: " + CAN_PARTIAL[tc]
        PASS.pop(tc, None)
    else:
        PASS[tc] = (ev, CS)
        PARTIAL.pop(tc, None)
WEBP = 'batch03-web.live.spec.mjs'; WU = 'frontend/tests/eventManagement.test.mjs + eventPresentation.test.mjs (npm run test:unit 26/26)'
PASS.update({
 'TC-MON-01': (WU + ' "toCents accepts whole VND and rejects lossy or unsafe input"', 'evidence/frontend-verification.json'),
 'TC-MON-02': (f'CanonicalEventApiIT#TC_TYP_01_S3_priceUpperBoundIsFloorOfMaxSafeIntegerOverTen; ' + WU + ' "toCents honours the API limit"', CS),
 'TC-MON-03': ('CanonicalEventApiIT#TC_TYP_01_S2_zeroPriceIsFreeAndNegativeIsRejected; LifecycleIT#aFullyDiscountedBundleOrderCompletesWithoutAProviderAndIssuesEveryTicket; EventLifecyclePostgresIT#aFreeReservationOfACancelledEventIsReleasedAndNeverTurnedIntoARefund', S),
 'TC-MON-04': ('VnpayGatewayTest (vnp_Amount = amount_cents, 5000000 for 5,000,000 cents); VnpayPaymentFlowIT (executed)', S),
 'TC-WEB-01': (WEBP + ' "catalog URL state (QA01)" (page/q/category in the URL, back/forward, refresh, share, reset to page 1) + "error state with retry"', 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-02': (WEBP + ' search + "TC-WEB-02/03 loading state" + empty result (URL state) + "error state with retry"', 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-03': (WEBP + ' "TC-WEB-02/03 ... ended or cancelled events are 404 pages without a purchase action" + "DRAFT and CANCELLED events are not exposed"', 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-04': (WEBP + ' "organizer sees only owned events with server-side filtering and pagination" (real totals; no count badges)', 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-05': (WEBP + ' organizer/admin status, category and text filters executed by the server, back to page 0', 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-06': (WEBP + ' "TC-WEB-06 create form defaults and PD-18 limits"', 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-07': (WEBP + ' "TC-WEB-07/09 edit form sends only changed fields, keeps the form on 409..." (captured PATCH bodies, seconds preserved, typed values kept after 409)', 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-09': (WEBP + ' "TC-WEB-07/09 ..." (single boundary rejected in the browser; clearSalesSchedule only when a schedule existed) + ' + WU + ' salesSchedule', 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-11': (WEBP + ' "TC-WEB-11 banner input rejects javascript:/http: and legacy unsafe banners are never rendered" + ' + WU, 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-12': (WEBP + ' "TC-WEB-12 ticket type form rules and disabled creation for cancelled events" (required price, fractional/over-limit blocked, bundle<=quota, exact L1 bound stored in cents)', 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-13': (WEBP + ' "TC-WEB-13 /manage and /admin guards for anonymous, USER, ORGANIZER and ADMIN"', 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-14': (WEBP + ' "TC-WEB-14 ... fit 375/768/1280" (catalog, pagination, manage list, cancel dialog; no horizontal overflow; screenshots WEB03-27-*)', 'evidence/playwright-batch03-summary.json'),
 'TC-WEB-15': (WU, 'evidence/frontend-verification.json'),
 'TC-REG-05': ('npm run test:unit 26/26; legacy Playwright on the final tree: full regression config 114/114 (auth incl. live admin login, buyer, vnpay, check-in, navigation, permissions, screen14-18) + screen13 10/10 + BATCH-03 live 29/29. The 7 failures that were present at baseline e9d5445 were each analysed (stale fixtures vs hardened BATCH-02 behaviour; no product defect) and corrected without weakening any security assertion (docs/qa/batch-03/legacy-playwright-disposition.md)', 'evidence/legacy-playwright-regression.json'),
 'TC-DB-12': ('MigrationV14GuardIT#aCompatibleLegacyDatasetMigratesAndOnlyNullCategoriesAreBackfilled and MigrationV15StorageIT (legacy dataset migrated on an isolated PostgreSQL container); pre-seed backup restored into a temporary database and compared by value (evidence/dataset/idempotency-and-preservation.md)', S),
 'TC-FIN-01': (f'{LC}#nothingNewCanBeSoldOrIssuedForACancelledEvent (payment refused, no payment_requests row); {AD}#cancelRacingPaymentInitiationStartsNoNewPaymentAfterTheCancellation', S),
})
for k in ('TC-MON-01','TC-MON-02','TC-MON-03','TC-MON-04','TC-WEB-01','TC-WEB-02','TC-WEB-03','TC-WEB-04','TC-WEB-05','TC-WEB-06','TC-WEB-07','TC-WEB-09','TC-WEB-11','TC-WEB-12','TC-WEB-13','TC-WEB-14','TC-WEB-15','TC-REG-05','TC-DB-12','TC-FIN-01'):
    PARTIAL.pop(k, None)
PASS.update({
 'TC-CONC-07': ('docs/qa/batch-03/concurrency-matrix.md: CanonicalConcurrencyMatrixIT (M1 edit x cancel, M2 edit x edit, M3 buyer-cancel x event-cancel, M4 transfer x cancel, M5 transfer x transfer, M6 rollback releases locks; 25 racing rounds each) + EventAdmissionContentionIT (cancel x reserve/guest/type/payment/fulfilment, rollback releases the gate) + EventLifecyclePostgresIT (cancel x reserve, queued SHARE/NKU, waitlist x cancel, edit lock x type creation) + CanonicalConcurrencyIT (date change x reserve/guest) + CanonicalLateIpnIT (IPN x cancel). Real PostgreSQL 16. No deadlock observed in the tested scenarios; no universal deadlock-freedom claim', CS),
 'TC-MON-05': ('frontend unit eventPresentation.test.mjs (formatCents/formatVnd exact, fractional and highest valid price) + batch03-web.live.spec.mjs "TC-MON-05 money is shown exactly..." (event detail: free/50.000đ/10,5đ/9.007.199.254.740,99đ; checkout totals 31,5 ₫ and 9.007.199.254.740,99 ₫; free checkout) + screen18.spec.mjs (Admin payment cents->VND 2.200.000). Catalog cards show no money by design. No unimplemented BATCH-05 screen was invented', 'evidence/playwright-batch03-summary.json'),
})
for k in ('TC-CONC-07','TC-MON-05','TC-FIN-02','TC-EVT-09-01'):
    PARTIAL.pop(k, None)
DEFERRED = {'TC-CONC-11': 'Transfer-specific comprehensive coverage is DEFERRED_APPROVED to BATCH-06 (Technical Lead, conditional). Condition met: the actual transfer lock path was inspected (L2 reservation -> ticket FOR UPDATE; no events lock, docs/design/batch-03/04-Transaction-and-Lock-Graph.md) so the Event Admission Gate introduces no lock-order inversion, and a focused regression ran on PostgreSQL: CanonicalConcurrencyMatrixIT#M4 (transfer x cancel, 25 rounds) and #M5 (transfer x transfer). Obligation retained for BATCH-06',
'TC-MON-06': 'Canonical text: allocation PD-16 [5001,5001,5000,5000] is owned and accepted by BATCH-04 (registered here only); cross-batch dependency, never PASS in BATCH-03'}
rows = list(csv.DictReader(open(os.path.join(R, 'docs/qa/batch-03/test-cases.csv'), encoding='utf-8-sig')))
ids = {r['test_case_id'] for r in rows}
unknown = [k for k in list(PASS) + list(PARTIAL) if k not in ids]
if unknown:
    sys.exit('unknown TC ids: %s' % unknown)
out = []
for r in rows:
    t = r['test_case_id']
    if t in DEFERRED:
        status, ev, path = 'DEFERRED', DEFERRED[t], 'docs/design/batch-03/13-Batch04-Locking-Delta.md'
    elif t in PASS:
        status, ev, path = 'PASS', PASS[t][0], PASS[t][1]
    elif t in PARTIAL:
        status, ev, path = 'PARTIAL', PARTIAL[t], 'evidence/backend-test-summary.json; evidence/playwright-batch03-summary.json'
    else:
        status, ev, path = 'NOT_RUN', '', ''
    out.append(dict(test_case_id=t, requirement_id=r['requirement_id'], acceptance_criterion_ids=r['acceptance_criterion_ids'], execution_status=status, evidence=ev, evidence_path=path))
dst = os.path.join(R, 'docs/qa/batch-03/test-execution-results.csv')
with open(dst, 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader(); w.writerows(out)
from collections import Counter
print(len(out), dict(Counter(o['execution_status'] for o in out)))
