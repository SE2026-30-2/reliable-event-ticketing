#!/usr/bin/env python3
"""Writes docs/qa/batch-04/findings-disposition.{csv,md}: all 27 original findings (F04-01..27, sub-findings kept) plus supplementary findings.

Every row states: original defect, severity, root cause, current implementation, source evidence, runtime verification (tests that
ran in the final regression - checked against the JUnit/Playwright reports by validate_batch04_artifacts.py), final disposition,
limitations and owning batch when anything remains. A finding is never resolved only because code changed: runtime evidence is required.
Dispositions: RESOLVED_VERIFIED | RESOLVED_WITH_LIMITATION | PARTIAL | DEFERRED | NOT_REPRODUCED
"""
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
QA = ROOT / 'docs/qa/batch-04'
S = 'backend/ticketing-platform/src/main/java/com/ticketing/'
C, A, K, Z = 'CanonicalReservationApiIT', 'Batch04ApiMatrixIT', 'Batch04ConcurrencyMatrixIT', 'Batch04ReservationConcurrencyIT'

F = [
 dict(id='F04-01', sev='High', defect='The 10-ticket account cap was counted before any lock, so parallel requests of one owner could exceed it.',
      root='Check-then-act on the cap with no per-account serialisation.', impl='Transaction-scoped account advisory lock A (namespace 0x0B04_0001, key = SHA-256 of normalised owner) taken first; the cap is re-counted under it.',
      src=S+'catalog/infrastructure/persistence/ReservationLockAdapter.java;'+S+'catalog/application/service/ReserveTicketApplicationService.java',
      rt=f'{Z}#sameAccountAcrossEventsAndTypes;{K}#R04_11_R04_12;{K}#R04_13;{K}#R04_14;{C}#TC_RES_04_03', disp='RESOLVED_VERIFIED',
      lim='Real-PG races of 2-5 parallel requests per owner and 60 buyers were exercised; no formal deadlock-freedom proof is claimed. Lock key collisions are safe by construction (cap re-counted under the lock) and tested (R04-17).', owner=''),
 dict(id='F04-02', sev='High', defect='Wrong precedence: the cap (429) was judged before missing resource (404) / closed window (409).',
      root='Cap check placed ahead of resource and window checks.', impl='Order now 401 -> 403 -> 404 -> 409(window) -> 429(cap) -> 409(quota) -> 409(waitlist priority) -> 400(coupon).',
      src=S+'catalog/application/service/ReserveTicketApplicationService.java', rt=f'{A}#R01_18;{A}#R01_19;{A}#R01_29;{A}#R01_41;{C}#TC_RES_01_07', disp='RESOLVED_VERIFIED', lim='', owner=''),
 dict(id='F04-03', sev='High', defect='Ticket-type entity loaded before its lock and merged whole-row: lost counter updates were possible.',
      root='Entity read before FOR UPDATE under an open persistence context.', impl='Scalar preview before locks; the ticket type is loaded only with FOR UPDATE (L3) after A/G/L1.',
      src=S+'catalog/application/service/ReserveTicketApplicationService.java', rt=f'{K}#R02_02;{K}#R02_06;{K}#R02_07;{K}#INT_18', disp='RESOLVED_VERIFIED',
      lim='Counters were re-derived from tickets after every concurrent run (equality asserted); same on the main DB (0 mismatches).', owner=''),
 dict(id='F04-04', sev='High', defect='A buyer could not cancel their own reservation (no backend, API or Web).', root='Missing implementation.',
      impl='POST /api/reservations/{id}/cancel (owner only, 204, idempotent, 409 when protected) + GET /api/reservations/{id}; Web cancel button with confirm.',
      src=S+'catalog/web/TicketController.java;'+S+'catalog/application/service/CancelReservationApplicationService.java;frontend/src/pages/CheckoutPage/Checkout.jsx',
      rt=f'{C}#TC_RES_05_01;{A}#R05_03;{A}#R05_07;{Z}#buyerCancelIsOwnerOnlyIdempotentAndRestoresInventory;pw:buyer#W-18;pw:b04bundle#bundle: quantity', disp='RESOLVED_VERIFIED',
      lim='Supplementary finding SF-01 (double release under concurrent cancel) was found and fixed while verifying this.', owner=''),
 dict(id='F04-05', sev='Medium', defect='Prices were allocated per bundle instead of over the whole reservation (PD-16).', root='Remainder spread per bundle.',
      impl='PriceCalculator splits the reservation net total over all tickets, lowest ordinals take the extra cent; checked arithmetic.', src=S+'catalog/domain/model/PriceCalculator.java',
      rt=f'PriceCalculatorTest#tcMon06CanonicalPd16Allocation;PriceCalculatorQaTest#PRC_12;{Z}#theCanonicalPd16AllocationIsPersistedAcrossTheWholeReservation;pw:b04bundle#bundle: quantity;pw:b04bundle#PD-16 remainder',
      disp='RESOLVED_VERIFIED', lim='Historical tickets keep their stored prices (D-12: no reconstruction of old discounts, no new discount column).', owner=''),
 dict(id='F04-06a', sev='Medium', defect='Waitlist leave took L3 before L0 (lock inversion against promote).', root='Lock order inversion.',
      impl='leave() locks the entry (L0) first; promotion goes L0 -> A -> G -> L1 -> L2 -> L5 -> L3 -> L4.', src=S+'catalog/application/service/WaitlistApplicationService.java;'+S+'catalog/application/service/WaitlistPromotionService.java',
      rt=f'{K}#INT_03;{K}#INT_07;{K}#R04_14', disp='RESOLVED_VERIFIED', lim='Bounded-wait real-PG race only; no exhaustive proof.', owner=''),
 dict(id='F04-06b', sev='Medium', defect='leave() set the entry CANCELLED even when the offered hold could not be cancelled (payment protection).', root='Status change not conditioned on the cancel outcome.',
      impl='Cancel outcome (CANCELLED / PROTECTED / NOTHING_TO_RELEASE) decides; a protected offer fails with 409 and the entry stays OFFERED.',
      src=S+'catalog/application/service/WaitlistApplicationService.java', rt='WaitlistApplicationServiceTest#decliningAnOfferThatAPaymentProtects;'+f'{A}#R05_24', disp='RESOLVED_VERIFIED',
      lim='Covered by unit + API IT; no PG race of leave-vs-payment for an offer.', owner=''),
 dict(id='F04-07', sev='Medium', defect='Expiry boundary used < instead of >=.', root='Inclusive deadline.', impl='Exclusive expiry: expired when now >= expiresAt, evaluated after locks; payment start at the boundary is refused.',
      src=S+'catalog/application/service/ReservationExpiryService.java', rt=f'ReservationExpiryServiceTest#theBoundaryIsExclusive;{A}#R03_21;{C}#TC_RES_03_01b', disp='RESOLVED_VERIFIED', lim='', owner=''),
 dict(id='F04-08', sev='Medium', defect='Expiry job: unbounded batch, no per-hold isolation, protected holds rescanned.', root='Single transaction, no keyset paging.',
      impl='Keyset paging by anchor id, one transaction per reservation, protected holds excluded by the candidate query, partial indexes.', src=S+'catalog/infrastructure/scheduling/ExpireReservationsJob.java',
      rt=f'ExpireReservationsJobTest#releasesEachCandidate;ExpireReservationsJobTest#pagesByAnchor;{A}#R03_22', disp='RESOLVED_WITH_LIMITATION',
      lim='All behavioural obligations of the finding (bounded pages, per-hold transaction isolation, protected holds not rescanned) are verified. Only large-volume performance/throughput of the sweep is unmeasured (index use verified by EXPLAIN on a small dataset).', owner='BATCH-14 (performance)'),
 dict(id='F04-09', sev='Medium', defect='Money arithmetic unchecked for overflow; price lacked an upper bound.', root='Plain long/int arithmetic.',
      impl='Math.multiplyExact/addExact; gross above 2^53-1 refused; price bounded to floor((2^53-1)/10) in TicketTypeApplicationService.MAX_PRICE_CENTS (service-level check, not a DTO @Max); quantity 1..10 (@Max on the reserve DTO).', src=S+'catalog/domain/model/PriceCalculator.java;'+S+'catalog/application/service/TicketTypeApplicationService.java',
      rt='PriceCalculatorQaTest#PRC_16;PriceCalculatorTest#overflowIsAnErrorNotAWrongPrice;PriceCalculatorTest#percentDiscountNeverOverflows;EventApiContractTest#ticketTypeBodiesWithMissingNegativeOrMalformedValuesAre400',
      disp='RESOLVED_VERIFIED', lim='An overflow can only arise from corrupt stored data and surfaces as 500 (ArithmeticException is intentionally not mapped to a 4xx); documented as expectation delta.', owner=''),
 dict(id='F04-10', sev='Medium', defect='Waitlist promotion dropped an entry when its account was at the hold cap instead of skipping it.', root='Cap refusal treated as permanent.',
      impl='WaitlistPromotionJob keeps the entry for cap, sold-out and lock-timeout refusals; only permanent refusals call giveUp.', src=S+'catalog/infrastructure/scheduling/WaitlistPromotionJob.java',
      rt=f'WaitlistPromotionJobTest#INT_06;{K}#INT_07;{K}#R04_14', disp='RESOLVED_VERIFIED', lim='Job decision logic is unit-tested; the PG race is covered by INT-07/R04-14. Waitlist fairness redesign remains BATCH-09.', owner='BATCH-09'),
 dict(id='F04-11', sev='Low', defect='Public quote did not check event visibility (leaked DRAFT/CANCELLED prices and coupons).', root='Quote skipped the visibility predicate.',
      impl='Quote of a non-PUBLISHED or finished event is an anonymous-looking 404, same body as a missing type.', src=S+'catalog/application/service/CouponApplicationService.java',
      rt=f'{A}#QTE_16_QTE_17_QTE_18_QTE_20;{A}#QTE_19;CouponApplicationServiceTest#quoteForADraftCancelledOrFinishedEventLooksLikeAMissingTicketType', disp='RESOLVED_VERIFIED', lim='', owner=''),
 dict(id='F04-12', sev='Medium', defect='Missing CHECK constraints (issued>=0, ticket status, price) and expiry/cap indexes.', root='Schema gaps.',
      impl='Forward-only migration V16 (validated CHECKs + partial indexes); applied to the main DB after a verified backup/restore.', src='backend/ticketing-platform/src/main/resources/db/migration/V16__reservation_inventory_integrity.sql',
      rt=f'MigrationV16GuardIT#;{A}#R02_10;{A}#R03_22', disp='RESOLVED_VERIFIED', lim='V16 is applied and must not be edited; any schema change needs a new forward migration.', owner=''),
 dict(id='F04-13', sev='Medium', defect='Guest invitations ignored waitlist priority (AC-GST-01-05).', root='Guest path did not look at WAITING entries.',
      impl='InviteGuests refuses (409, nothing written) when the remainder after the waitlist share cannot cover the invitation.', src=S+'catalog/application/service/InviteGuestsApplicationService.java',
      rt=f'InviteGuestsApplicationServiceTest#tcGst0105;InviteGuestsApplicationServiceTest#guestsMayTakeWhatIsLeftAfterTheWaitlistShare;{K}#INT_17;Batch04ClosureIT#GST_01;Batch04ClosureIT#GST_02;Batch04ClosureIT#GST_03', disp='RESOLVED_VERIFIED',
      lim='Behaviour change in the Guest module was disclosed to the TL. Now verified over real HTTP on real PostgreSQL: 409 with no tickets, no counter change and no waitlist change when the unreserved quota is insufficient; success when quota remains; no waiting entry = no restriction.', owner=''),
 dict(id='F04-14', sev='Medium', defect='No reservation read API; the checkout countdown used the client clock.', root='Missing API.',
      impl='GET /api/reservations/{id} returns status, expiresAt, serverTime, canCancel/canPay; the Web derives the offset from serverTime and re-syncs every 60 s / on tab focus.',
      src=S+'catalog/web/TicketController.java;frontend/src/pages/CheckoutPage/Checkout.jsx', rt=f'{A}#DET_01;{A}#DET_04;pw:buyer#W-15;pw:buyer#W-26;pw:b04web#buyer reserves through the UI', disp='RESOLVED_VERIFIED', lim='', owner=''),
 dict(id='F04-15', sev='High', defect='No concurrency tests for reserve / cap / cancel / expiry.', root='Test gap.', impl='Real-PostgreSQL concurrency suites with latches and bounded waits.',
      src='backend/ticketing-platform/src/test/java/com/ticketing/'+Z+'.java;backend/ticketing-platform/src/test/java/com/ticketing/'+K+'.java',
      rt=f'{Z}#;{K}#', disp='RESOLVED_VERIFIED', lim='Races are repeated tens of times, not soak-tested for minutes; the 60 s mixed stress from the design was implemented as INT-18 with a shorter bounded duration.', owner=''),
 dict(id='F04-16', sev='Medium', defect='Reserve must follow the Event-first lock order introduced by BATCH-03.', root='Dependency on the BATCH-03 baseline.',
      impl='The BATCH-03 baseline (a58dd33) is in place; reserve takes A, then G/L1, then L2.., unchanged semantics for existing event operations.', src=S+'catalog/application/service/ReserveTicketApplicationService.java',
      rt=f'EventAdmissionContentionIT#;{K}#INT_08;{K}#R04_17', disp='RESOLVED_VERIFIED', lim='', owner=''),
 dict(id='F04-17', sev='Medium', defect='No injectable Clock for expiry tests and no lock_timeout.', root='Dependency/test gap.',
      impl='Clock bean used by reserve/expiry/cancel; lock_timeout 5 s (D-11) maps to 503 + Retry-After.', src=S+'catalog/infrastructure/persistence/ReservationLockAdapter.java;'+S+'shared/web/error/GlobalExceptionHandler.java',
      rt=f'{Z}#aBlockedAccountLockEndsInABoundedTemporaryFailure;ReservationExpiryServiceTest#locksEventBeforeTheReservation;ReservationExpiryServiceTest#theBoundaryIsExclusive;{A}#R03_21', disp='RESOLVED_VERIFIED',
      lim='Observation (not part of this finding): the rate-limit filter keeps Clock.systemUTC(); its tests shorten the window and wait in real time. Recorded for BATCH-14; expiry/reserve/cancel logic is fully clock-injectable and tested at the boundary.', owner=''),
 dict(id='F04-18', sev='Low', defect='Comment on Ticket.reservationExpiresAt claimed it is null once the ticket leaves RESERVED.', root='Wrong documentation.',
      impl='Comment corrected: the deadline is retained as history (268 ISSUED and 142 CANCELLED rows on the main DB keep it).', src=S+'catalog/domain/model/Ticket.java',
      rt=f'{A}#DET_06', disp='RESOLVED_VERIFIED', lim='', owner=''),
 dict(id='F04-19', sev='High', defect='Reserve still loaded the preview entity before L3 (same root as F04-03).', root='See F04-03.', impl='See F04-03 (scalar preview projection).',
      src=S+'catalog/application/service/ReserveTicketApplicationService.java', rt=f'{K}#R02_02;{K}#INT_18', disp='RESOLVED_VERIFIED', lim='', owner=''),
 dict(id='F04-20', sev='Medium', defect='Waitlist leave/join were not covered by the BATCH-03 locking change.', root='Dependency.', impl='leave() takes L0 first; join is cap/quota checked; promotion order is L0->A->G.',
      src=S+'catalog/application/service/WaitlistApplicationService.java', rt=f'{K}#INT_03;WaitlistApplicationServiceTest#', disp='RESOLVED_WITH_LIMITATION',
      lim='leave-vs-promote is raced on real PG; join-vs-reserve quota priority is covered by unit tests only (waitlist fairness/priority redesign belongs to the waitlist batch).', owner='BATCH-09'),
 dict(id='F04-21', sev='Medium', defect='Open-session-in-view (default on) can return an entity loaded before a lock after the lock query.', root='Early entity load + persistence-context reuse.',
      impl='Reservation, cancel, expiry and promotion paths use scalar projections / FOR UPDATE reads only; the ownership check of buyer cancel loads no entity before the lock (see SF-01).', src=S+'catalog/application/service/CancelReservationApplicationService.java',
      rt=f'{Z}#duplicateAndConcurrentCancellationReleaseExactlyOnce;{K}#INT_18;{K}#R05_15;{K}#R05_16;Batch04ClosureIT#R05_25', disp='RESOLVED_WITH_LIMITATION',
      lim='Every reservation/inventory mutation path was audited (docs/qa/batch-04/osiv-mutation-path-audit.md): scalar ownership projection, lock first, fresh read after the lock, counters only under the ticket-type row lock; the one confirmed defect of this class (SF-01) is fixed with a regression test. Open-session-in-view is intentionally NOT disabled globally.', owner='BATCH-12 (global OSIV decision); BATCH-14 (performance)'),
 dict(id='F04-22', sev='Medium', defect='Protected holds of a cancelled event could live forever and count towards the cap.', root='BA dependency.',
      impl='Cap = physical RESERVED tickets of the normalised owner. Unprotected holds of a cancelled event are released before TTL; PENDING/COMPLETED-protected holds remain until the payment resolves.',
      src=S+'catalog/application/service/ReservationExpiryService.java', rt=f'{Z}#holdsOfACancelledEventAreReleasedEvenBeforeTheirTtl;{A}#R04_05', disp='RESOLVED_WITH_LIMITATION',
      lim='A hold protected by a stuck PENDING payment still counts towards the cap until BATCH-05 reconciliation resolves it.', owner='BATCH-05'),
 dict(id='F04-23', sev='Medium', defect='Cancelling an event did not release holds (XB-01).', root='Missing cascade.',
      impl='The expiry sweep releases unprotected holds of CANCELLED events before their TTL; protected ones stay and a COMPLETED payment becomes REFUND_REQUIRED (RB-1).',
      src=S+'catalog/application/service/ReservationExpiryService.java', rt=f'{Z}#holdsOfACancelledEventAreReleasedEvenBeforeTheirTtl;{K}#INT_08;ReservationExpiryServiceTest#aCancelledEventsUnprotectedHold', disp='RESOLVED_WITH_LIMITATION',
      lim='Refund execution for REFUND_REQUIRED is BATCH-05 (XB-19).', owner='BATCH-05'),
 dict(id='F04-24', sev='Low', defect='TicketType.hasRemainingQuota int addition could overflow.', root='int arithmetic.', impl='long arithmetic.', src=S+'catalog/domain/model/TicketType.java',
      rt='TicketTypeQuotaTest#R02_11', disp='RESOLVED_VERIFIED', lim='Observation (not part of this finding): the ticket-type API has no upper bound on quota (only @Min(1)); with long arithmetic an overflow is impossible. An API upper bound would change a shared DTO contract and is recorded for BATCH-14 validation hardening.', owner=''),
 dict(id='F04-25', sev='Medium', defect='Authorisation declared in three independent lists (SecurityConfig, CurrentAuthorityFilter, RateLimitFilter) defaulting to permitAll.', root='Design risk.',
      impl='The new reservation routes were added to all three lists and a test asserts every role-bearing route is covered by the authority filter; the duplication itself was not removed.',
      src=S+'shared/config/SecurityConfig.java;'+S+'shared/security/CurrentAuthorityFilter.java', rt='EventAuthorityRoutesTest#everyRoleBearingSecurityConfigRouteIsCoveredByTheCurrentAuthorityFilter;BuyerEndpointsSecurityTest#reservationDetailAndBuyerCancelNeedALogin;Batch04RateLimitIT#R04_10;Batch04RoutePolicyIT#everyBatch04RouteIsDeclaredInSecurityConfigAndInTheCurrentAuthorityFilter;Batch04RoutePolicyIT#onlyReserveIsRateLimitedByDesignDetailAndCancelAreNot;Batch04RoutePolicyIT#theRouteByCallerMatrixKeepsEveryContract;Batch04RoutePolicyIT#anUnverifiedOwnerStillReadsAndCancelsButNeverReservesAnew;Batch04RoutePolicyIT#aGarbageBearerTokenIsRefusedWith401OnEveryAuthenticatedRoute',
      disp='RESOLVED_WITH_LIMITATION', lim='Route-policy matrix for the actual BATCH-04 endpoints is executed and documented (docs/qa/batch-04/route-policy-matrix.md; 401/403/404/409/429/503 preserved; ADMIN has no buyer-ownership bypass). The three hand-maintained lists and the permit-all default remain by decision: central route-policy evaluation is a shared-contract change.', owner='BATCH-14 (central route-policy evaluation)'),
 dict(id='F04-26', sev='Medium', defect='The payment guard did not protect a hold whose payment is REFUND_REQUIRED.', root='Dependency on RB-1 semantics.',
      impl='D-15prime: only PENDING/COMPLETED protect; REFUND_REQUIRED is a durable obligation on the preserved payment row and the hold is releasable.', src=S+'payment/infrastructure/catalog/ReservationPaymentGuardAdapter.java',
      rt=f'{A}#R03_09;{A}#R05_11;{Z}#aPendingOrCompletedPaymentProtects', disp='RESOLVED_WITH_LIMITATION',
      lim='Captured funds CAN coexist with released inventory in this state; refund execution is BATCH-05 (XB-19). Earlier wording claiming otherwise was withdrawn in 04-Transaction-and-Lock-Graph.md.', owner='BATCH-05'),
 dict(id='F04-27', sev='Low', defect='The mocked Playwright API allocated prices differently from the real backend.', root='Test double drift.',
      impl='The mock allocates PD-16 and live specs check the real backend for the same case.', src='frontend/tests/buyer-flow.spec.mjs;frontend/tests/batch04-bundle.live.spec.mjs',
      rt='pw:buyer#TC-MON-06 (Web);pw:b04bundle#PD-16 remainder', disp='RESOLVED_VERIFIED', lim='', owner=''),
]
SUP = [
 dict(id='SF-01', sev='High', defect='Concurrent buyer cancellation of one reservation released the inventory twice (reserved_count could go below the held tickets).',
      root='The ownership check loaded the tickets before the reservation lock; the losing racers acted on a stale persistence-context snapshot and released again (F04-21 class).',
      impl='Ownership is verified with a scalar query that loads no entity ahead of the lock; the release re-reads tickets under L2.', src=S+'catalog/application/service/CancelReservationApplicationService.java',
      rt=f'{Z}#duplicateAndConcurrentCancellationReleaseExactlyOnce;{K}#R05_15;{K}#R05_16', disp='RESOLVED_VERIFIED', lim='', owner=''),
 dict(id='SF-02', sev='Medium', defect='Guest invitations could take quota owed to the waitlist (same as F04-13, found as a current AC-GST-01-05 violation).', root='see F04-13', impl='see F04-13',
      src=S+'catalog/application/service/InviteGuestsApplicationService.java', rt='InviteGuestsApplicationServiceTest#tcGst0105;Batch04ClosureIT#GST_01;Batch04ClosureIT#GST_02;Batch04ClosureIT#GST_03', disp='RESOLVED_VERIFIED', lim='see F04-13 (HTTP integration on real PostgreSQL added)', owner=''),
 dict(id='SF-03', sev='Medium', defect='A fractional quantity (1.5) was silently truncated to 1 on reserve.', root='Jackson lenient number coercion on the request DTO.',
      impl='StrictWholeNumber deserializer: 1.5 and "a" are 400.', src=S+'catalog/web/dto/ReserveTicketRequest.java', rt=f'{A}#R01_38', disp='RESOLVED_VERIFIED', lim='', owner=''),
 dict(id='SF-04', sev='Low', defect='Quota addition in TicketType used int arithmetic (see F04-24).', root='see F04-24', impl='see F04-24', src=S+'catalog/domain/model/TicketType.java', rt='TicketTypeQuotaTest#R02_11', disp='RESOLVED_VERIFIED', lim='', owner=''),
 dict(id='SF-05', sev='Medium', defect='The Dataset v3.0 seeder sent forceOutcome=SUCCESS which the MOCK gateway does not recognise (random 90% outcome), producing 11 FAILED payments for scenarios meant to be PAID.',
      root='Seeder script defect (MOCK honours only COMPLETED/FAILED).', impl='Seeder uses COMPLETED, records PAID only when the payment is COMPLETED, re-drives the 11 reservations; 13 FAILED MOCK payments are kept as legitimate history (11 retried + 2 earlier).',
      src='backend/ticketing-platform/scripts/seed-standard-reservation-dataset-v3.ps1', rt='dataset_reconcile.py report (0 problems); Playwright live specs read the seeded data', disp='RESOLVED_VERIFIED', lim='MOCK amounts are demonstration values, not revenue.', owner=''),
 dict(id='SF-06', sev='Low', defect='EXPIRED ticket-status fixture could not exist under the V16 status CHECK.', root='Fixture used a status outside the supported set.',
      impl='Fixture replaced by CANCELLED with an expired deadline (equivalent assertion); the explicit V16 rejection test of unsupported statuses is retained.', src='backend/ticketing-platform/src/test/java/com/ticketing/MigrationV16GuardIT.java',
      rt='MigrationV16GuardIT#anUnsupportedTicketStatusStopsTheMigration', disp='RESOLVED_VERIFIED', lim='', owner=''),
]


def main():
    cols = ['finding_id', 'severity', 'original_defect', 'root_cause', 'current_implementation', 'source_evidence', 'runtime_verification', 'final_disposition', 'limitations', 'owning_batch_if_deferred']
    rows = [{'finding_id': f['id'], 'severity': f['sev'], 'original_defect': f['defect'], 'root_cause': f['root'], 'current_implementation': f['impl'], 'source_evidence': f['src'],
             'runtime_verification': f['rt'], 'final_disposition': f['disp'], 'limitations': f['lim'], 'owning_batch_if_deferred': f['owner']} for f in F + SUP]
    with open(QA / 'findings-disposition.csv', 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); [w.writerow(r) for r in rows]
    (QA / 'findings-disposition.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    cnt = {}
    for r in rows:
        cnt[r['final_disposition']] = cnt.get(r['final_disposition'], 0) + 1
    md = ['# BATCH-04 — Findings disposition (F04-01..27 + supplementary)', '',
          'Generated by `output/system-audit/ba-v2.1/remediation/BATCH-04/tools/build_findings_disposition.py`. A finding is **never** closed because code changed: the "runtime verification" column lists the tests that ran in the final regression (the artifact validator resolves every `Class#method` entry against the JUnit/Playwright reports). Nothing here is an acceptance decision — TL/QA Lead and the Project Owner decide.', '',
          f'Counts: {json.dumps(cnt)} over {len(rows)} rows (27 original findings incl. sub-findings F04-06a/b, which replace the single F04-06 row, plus {len(SUP)} supplementary). Reassessed at the closure decision: every limitation was re-read against the original finding definition; core expiry/Clock/locking obligations stay inside BATCH-04 and only genuine out-of-scope observations carry an owner.', '']
    for r in rows:
        md += [f'## {r["finding_id"]} — {r["final_disposition"]} (severity {r["severity"]})', '', f'- **Original defect:** {r["original_defect"]}', f'- **Root cause:** {r["root_cause"]}',
               f'- **Current implementation:** {r["current_implementation"]}', f'- **Source evidence:** {r["source_evidence"].replace(";", "; ")}', f'- **Runtime verification:** {r["runtime_verification"].replace(";", "; ")}',
               f'- **Limitations:** {r["limitations"] or "none recorded"}', f'- **Owner if deferred:** {r["owning_batch_if_deferred"] or "—"}', '']
    (QA / 'findings-disposition.md').write_text('\n'.join(md), encoding='utf-8')
    print(json.dumps({'rows': len(rows), 'dispositions': cnt}))


if __name__ == '__main__':
    main()
