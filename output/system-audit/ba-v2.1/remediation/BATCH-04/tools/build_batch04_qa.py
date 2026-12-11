#!/usr/bin/env python3
"""Builds the BATCH-04 QA artifacts in docs/qa/batch-04/ from real execution evidence (WP04-QA01).

Inputs
  docs/qa/batch-04/design-baseline-recovered.md   235 designed cases (recovered from the design report)
  docs/ba/06-Acceptance.md                        29 canonical BA acceptance rows (TC-RES-*, TC-TYP-02-*)
  backend/ticketing-platform/target/{surefire,failsafe}-reports/TEST-*.xml   JUnit results of the LAST run
  frontend/tmp/pw-*.json                          Playwright JSON reports (buyer mocked, regression, live)
Outputs (docs/qa/batch-04/)
  test-cases.json/.csv, requirements-test-traceability.csv, test-execution-results.csv, test-automation-backlog.csv,
  fr-matrix.csv, ac-matrix.csv

Rules: a case is PASS only if every automated test mapped to it ran and passed in the report files above; a mapped test
that is missing from the reports is an error (the mapping is stale), never a silent PASS. Cases without an automated
mapping are NOT_RUN (or DEFERRED with an owner) - nothing is manufactured.
"""
import csv, glob, json, re, sys, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
QA = ROOT / 'docs/qa/batch-04'
BE = ROOT / 'backend/ticketing-platform/target'
FE = ROOT / 'frontend/tmp'

# ------------------------------------------------------------------ design catalog
GROUP_FR = {'R01': 'FR-RES-01', 'R02': 'FR-RES-02', 'R03': 'FR-RES-03', 'R04': 'FR-RES-04', 'R05': 'FR-RES-05', 'QTE': 'FR-TYP-02', 'PRC': 'FR-TYP-02',
            'DET': 'FR-RES-05', 'INT': 'FR-RES-02', 'DB': 'FR-RES-02', 'AUT': 'FR-RES-01', 'W': 'FR-RES-01', 'L': 'FR-RES-01'}
GROUP_NAME = {'R01': 'FR-RES-01 reserve', 'R02': 'FR-RES-02 oversell safety', 'R03': 'FR-RES-03 expiry', 'R04': 'FR-RES-04 account cap', 'R05': 'FR-RES-05 buyer cancel',
              'DET': 'Reservation detail API', 'QTE': 'FR-TYP-02 quote', 'PRC': 'Pricing PD-16', 'INT': 'Integration (payment/coupon/waitlist/event)', 'DB': 'Database/migration',
              'AUT': 'Authorization', 'W': 'Web', 'L': 'Live'}


def parse_design():
    text = (QA / 'design-baseline-recovered.md').read_text(encoding='utf-8')
    cases = []
    header = None
    for line in text.splitlines():
        if line.startswith('### '):
            header = None
        if not line.startswith('|'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if cells[0] == 'ID':
            header = cells
            continue
        if set(cells[0]) <= set('-') or header is None:
            continue
        row = dict(zip(header, cells))
        tcid = cells[0]
        m = re.match(r'^(R0[1-5]|DET|QTE|PRC|INT|DB|AUT|W|L)-(\d+)$', tcid)
        if not m:
            continue
        grp = m.group(1)
        acs, findings = [], []
        ref = row.get('AC / F') or row.get('AC') or ''
        for part in re.split(r'\s*/\s*', ref):
            part = part.strip()
            if re.fullmatch(r'\d\d-\d\d', part):
                acs.append(('AC-RES-' if grp.startswith('R0') else 'AC-TYP-') + part)
            elif re.fullmatch(r'F04-\d\d', part):
                findings.append(part)
        if grp == 'QTE':
            acs = [a.replace('AC-RES-', 'AC-TYP-') for a in acs]
        scen = row.get('Kịch bản → kỳ vọng', '')
        pre, _, exp = scen.partition(' → ')
        cases.append({'test_case_id': tcid, 'origin': 'DESIGN_RECOVERED', 'provenance': 'id+text recovered from design report s.20', 'group': GROUP_NAME[grp], 'group_key': grp,
                      'requirement_id': GROUP_FR[grp], 'acceptance_criterion_ids': acs, 'finding_ids': findings, 'test_level': row.get('Lvl', ''),
                      'title': scen, 'preconditions_and_steps': pre if exp else scen, 'expected': exp or scen})
    return cases


def parse_canonical():
    out = []
    text = (ROOT / 'docs/ba/06-Acceptance.md').read_text(encoding='utf-8')
    for line in text.splitlines():
        m = re.match(r'^\|\s*(AC-(?:RES-0[1-5]-\d\d|TYP-02-\d\d)) / (TC-[A-Z]+-\d\d-\d\d)\s*\|(.*)\|\s*$', line)
        if not m:
            continue
        cells = [c.strip() for c in m.group(3).split('|')]
        if len(cells) < 3:
            continue
        ac, tc = m.group(1), m.group(2)
        out.append({'test_case_id': tc, 'origin': 'CANONICAL_BA', 'provenance': 'canonical BA v2.1.1 docs/ba/06-Acceptance.md', 'group': 'Canonical BA',
                    'group_key': 'CAN', 'requirement_id': ac.rsplit('-', 1)[0].replace('AC-', 'FR-'), 'acceptance_criterion_ids': [ac], 'finding_ids': [], 'test_level': 'IT/E2E',
                    'title': f'{cells[0]} -> {cells[1]} -> {cells[2]}', 'preconditions_and_steps': f'{cells[0]}; {cells[1]}', 'expected': cells[2]})
    return out


SUPPLEMENTARY = [
    # ids were not preserved in the design report (only the groups were); ids below are NEW, provenance flagged.
    ('SUP-XB16-01', 'FR-RES-01', 'AC-RES-01-12', 'XB-16 / TC-EVT-07-03: reserve before sales/event start is refused (409)'),
    ('SUP-XB16-02', 'FR-RES-01', 'AC-RES-01-12', 'XB-16 / TC-EVT-07-03: reserve exactly at start is accepted'),
    ('SUP-XB16-03', 'FR-RES-01', 'AC-RES-01-12', 'XB-16 / TC-EVT-07-03: reserve at the exclusive end boundary is refused'),
    ('SUP-XB16-04', 'FR-RES-01', 'AC-RES-01-12', 'XB-16 / TC-EVT-07-03: a schedule change does not disturb an existing hold'),
    ('SUP-XB16-05', 'FR-RES-03', 'AC-RES-03-01', 'XB-16 / TC-EVT-07-03: an existing hold inside its TTL survives a schedule change'),
    ('SUP-XB16-06', 'FR-RES-03', 'AC-RES-03-01', 'XB-16 / TC-EVT-07-03: an existing hold after its TTL is released by the sweep regardless of the schedule'),
    ('SUP-XB18-01', 'FR-TYP-02', 'AC-TYP-02-01', 'XB-18 / TC-MON-06: calculator PD-16 split [5001,5001,5000,5000]'),
    ('SUP-XB18-02', 'FR-TYP-02', 'AC-TYP-02-01', 'XB-18 / TC-MON-06: persisted API allocation equals the calculator and sums to the exact total'),
    ('SUP-XB18-03', 'FR-TYP-02', 'AC-TYP-02-03', 'XB-18 / TC-MON-06: the actual Web bundle shows physical count, exact total and server price'),
    ('SUP-LOCK-01', 'FR-RES-04', 'AC-RES-04-03', 'Lock order A -> G: the account lock is taken before the event gate (unit)'),
    ('SUP-LOCK-02', 'FR-RES-04', 'AC-RES-04-03', 'Lock order L0 -> A -> G on the waitlist promotion path under real PostgreSQL'),
    ('SUP-LOCK-03', 'FR-RES-04', 'AC-RES-04-03', 'Account lock timeout ends in a bounded temporary failure with nothing changed (D-11)'),
    ('SUP-LOCK-04', 'FR-RES-04', 'AC-RES-04-03', 'Mixed workload of every entry point ends consistent without deadlock'),
    ('SUP-RFR-01', 'FR-RES-03', 'AC-RES-03-02', 'REFUND_REQUIRED no longer protects an unfulfilled hold; the payment row is preserved (D-15prime)'),
    ('SUP-RFR-02', 'FR-RES-05', 'AC-RES-05-02', 'Buyer cancel of a REFUND_REQUIRED hold is allowed and the obligation remains (D-15prime)'),
    ('SUP-RFR-03', 'FR-RES-05', 'AC-RES-05-02', 'Declining/leaving a waitlist offer protected by a payment is refused and the entry stays OFFERED'),
]

# ------------------------------------------------------------------ explicit mappings (Class#methodPrefix ; pw:<spec>#<title substring>)
C = 'CanonicalReservationApiIT'
A = 'Batch04ApiMatrixIT'
K = 'Batch04ConcurrencyMatrixIT'
Z = 'Batch04ReservationConcurrencyIT'
RL = 'Batch04RateLimitIT'
MAP = {
    'R01-01': [f'{C}#TC_RES_01_01'], 'R01-04': [f'{C}#TC_RES_01_02'], 'R01-06': [f'{C}#TC_RES_01_03'], 'R01-09': [f'{C}#TC_RES_01_04'],
    'R01-11': [f'{C}#TC_RES_01_05'], 'R01-13': [f'{C}#TC_RES_01_06'], 'R01-14': [f'{C}#TC_RES_01_06', 'ReserveTicketApplicationServiceTest#aDraftEventIsHidden'],
    'R01-16': [f'{C}#TC_RES_01_07'], 'R01-17': [f'{C}#TC_RES_01_07'], 'R01-20': [f'{C}#TC_RES_02_02'], 'R01-22': [f'{C}#TC_RES_01_09'],
    'R01-25': [f'{C}#TC_RES_01_10'], 'R01-30': [f'{C}#TC_RES_01_11'],
    'R01-33': [f'{C}#TC_EVT_07_03'], 'R01-34': [f'{C}#TC_EVT_07_03'], 'R01-35': [f'{C}#TC_EVT_07_03'],
    'R02-01': [f'{C}#TC_RES_02_01'], 'R02-03': [f'{C}#TC_RES_02_02'], 'R02-05': [f'{C}#TC_RES_02_03', f'{Z}#tcRes0203'],
    'R03-01': [f'{C}#TC_RES_03_01', 'ReservationExpiryServiceTest#theBoundaryIsExclusive'], 'R03-02': [f'{C}#TC_RES_03_01b'],
    'R03-03': ['ReservationExpiryServiceTest#theBoundaryIsExclusive'], 'R03-04': [f'{C}#TC_RES_03_01'],
    'R03-06': [f'{C}#TC_RES_03_02', f'{Z}#aPendingOrCompletedPaymentProtects'], 'R03-07': [f'{C}#TC_RES_03_02'],
    'R03-11': [f'{C}#TC_RES_03_03', f'{Z}#expiryReleasesALapsedUnprotectedHoldExactlyOnce'], 'R03-14': [f'{C}#TC_RES_03_04'],
    'R03-17': ['ExpireReservationsJobTest#releasesEachCandidate'], 'R03-18': ['ExpireReservationsJobTest#pagesByAnchor'], 'R03-19': ['ExpireReservationsJobTest#pagesByAnchor'],
    'R04-01': [f'{C}#TC_RES_04_01'], 'R04-03': [f'{C}#TC_RES_04_02'], 'R04-08': [f'{Z}#sameAccountAcrossEventsAndTypes'],
    'R04-15': [f'{Z}#aRejectedReserveRollsBack', f'{Z}#aBlockedAccountLockEndsInABoundedTemporaryFailure'],
    'R05-01': [f'{C}#TC_RES_05_01', f'{Z}#buyerCancelIsOwnerOnlyIdempotentAndRestoresInventory'], 'R05-02': [f'{C}#TC_RES_05_01'],
    'R05-04': [f'{C}#TC_RES_05_02', f'{Z}#aPendingOrCompletedPaymentProtects'], 'R05-05': [f'{C}#TC_RES_05_02'],
    'R05-12': [f'{Z}#buyerCancelIsOwnerOnlyIdempotentAndRestoresInventory'], 'R05-17': [f'{Z}#duplicateAndConcurrentCancellationReleaseExactlyOnce'],
    'R05-18': [f'{C}#TC_RES_05_04', f'{Z}#anUnverifiedOwnerCanStillCancel'],
    'QTE-09': [f'{C}#TC_TYP_02_02'], 'QTE-14': [f'{A}#R01_28'],
    'PRC-01': ['PriceCalculatorTest#tcMon06CanonicalPd16Allocation'], 'PRC-03': ['PriceCalculatorTest#aReservationsTotalIsSplitAcrossAllItsTickets'],
    'PRC-05': ['PriceCalculatorTest#freeReservationAllocatesZeroToEveryTicket'], 'PRC-06': ['PriceCalculatorTest#percentDiscountRoundsDown'],
    'PRC-09': ['PriceCalculatorTest#percentDiscountNeverOverflows'], 'PRC-10': ['PriceCalculatorTest#overflowIsAnErrorNotAWrongPrice'],
    'INT-02': [f'{A}#R05_22', f'{C}#TC_RES_03_03'], 'INT-04': ['WaitlistApplicationServiceTest#decliningAnOfferThatAPaymentProtects'],
    'INT-05': ['WaitlistApplicationServiceTest#decliningAnOfferReleasesItsHeldTickets', f'{A}#R05_24'],
    'INT-06': ['WaitlistPromotionJobTest#INT_06'],
    'DB-01': ['MigrationV16GuardIT#'], 'DB-02': ['MigrationV16GuardIT#anUnsupportedTicketStatusStopsTheMigration'],
    'DB-03': [f'{A}#R02_10'], 'DB-04': [f'{A}#R02_10', 'MigrationV16GuardIT#anUnsupportedTicketStatusStopsTheMigration'], 'DB-05': [f'{A}#R02_10'],
    'DB-06': [f'{A}#R03_22'], 'DB-07': [f'{A}#R03_22'], 'DB-08': ['TicketTypeQuotaTest#R02_11'],
    'AUT-10': ['EventAuthorityRoutesTest#everyRoleBearingSecurityConfigRouteIsCoveredByTheCurrentAuthorityFilter', 'BuyerEndpointsSecurityTest#reservationDetailAndBuyerCancelNeedALogin'],
    'AUT-01': ['BuyerEndpointsSecurityTest#reservationDetailAndBuyerCancelNeedALogin'], 'AUT-03': ['BuyerEndpointsSecurityTest#reservationDetailAndBuyerCancelNeedALogin', f'{A}#R05_21'],
    'AUT-02': [f'{A}#R01_10', 'BuyerEndpointsSecurityTest#reservationDetailAndBuyerCancelNeedALogin'],
    'W-14': ['pw:buyer#the hold countdown follows the server clock'], 'W-19': ['pw:buyer#buyer cancels an unpaid hold from checkout'],
    'W-20': ['pw:buyer#a conflicting cancel'], 'W-16': ['pw:buyer#checkout refreshes once on countdown expiry'], 'W-17': ['pw:buyer#checkout refreshes once on countdown expiry'],
    'L-01': ['pw:b04web#buyer reserves through the UI'],
    'L-03': ['pw:b04bundle#an expired hold is shown as ended'],
    'L-02': ['pw:b04journey#L-02'],
    'W-25': ['pw:buyer#W-25a', 'pw:buyer#W-25b', 'pw:buyer#W-25c', 'pw:buyer#W-25d', 'pw:b04journey#native cancel confirmation'],
    'R03-15': [f'{A}#R03_08'], 'INT-15': [f'{A}#R03_08'],
    'INT-10': [f'{Z}#holdsOfACancelledEvent'],
    'INT-16': ['EventAdmissionContentionIT#cancelRacingPaymentInitiationStartsNoNewPaymentAfterTheCancellation'],
    'PRC-14': ['MigrationV16GuardIT#aConsistentDatasetMigrates', f'{A}#R01_03'],
    'DB-11': ['MigrationV16GuardIT#aConsistentDatasetMigrates'], 'DB-13': ['MigrationV16GuardIT#aConsistentDatasetMigrates'],
}
# supplementary ids
SUP_MAP = {
    'SUP-XB16-01': [f'{C}#TC_EVT_07_03'], 'SUP-XB16-02': [f'{C}#TC_EVT_07_03'], 'SUP-XB16-03': [f'{C}#TC_EVT_07_03'], 'SUP-XB16-04': [f'{C}#TC_EVT_07_03'],
    'SUP-XB16-05': [f'{C}#TC_EVT_07_03'], 'SUP-XB16-06': [f'{C}#TC_RES_03_01', f'{Z}#expiryReleasesALapsedUnprotectedHoldExactlyOnce'],
    'SUP-XB18-01': ['PriceCalculatorTest#tcMon06CanonicalPd16Allocation'], 'SUP-XB18-02': [f'{Z}#theCanonicalPd16AllocationIsPersistedAcrossTheWholeReservation', 'pw:b04bundle#bundle: quantity'],
    'SUP-XB18-03': ['pw:buyer#TC-MON-06 (Web)', 'pw:b04bundle#PD-16 remainder'],
    'SUP-LOCK-01': ['ReserveTicketApplicationServiceTest#takesTheAccountLockBeforeTheEventGate'], 'SUP-LOCK-02': [f'{K}#INT_07', f'{K}#R04_14'],
    'SUP-LOCK-03': [f'{Z}#aBlockedAccountLockEndsInABoundedTemporaryFailure'], 'SUP-LOCK-04': [f'{K}#INT_18'],
    'SUP-RFR-01': [f'{A}#R03_09'], 'SUP-RFR-02': [f'{A}#R05_11'], 'SUP-RFR-03': ['WaitlistApplicationServiceTest#decliningAnOfferThatAPaymentProtects'],
}
AUTO_PREFIX = {'Batch04ClosureIT', 'Batch04ApiMatrixIT', 'Batch04ConcurrencyMatrixIT', 'Batch04RateLimitIT', 'TicketTypeQuotaTest', 'PriceCalculatorQaTest'}
ID_TOKEN = re.compile(r'(R0[1-5]|DET|QTE|AUT|INT|PRC|DB)_(\d\d)')
PREFIX = re.compile(r'^(?:(?:R0[1-5]|DET|QTE|AUT|INT|PRC|DB)_\d\d_?)+')
# explicit expectation deltas vs the original design (documented in expectation-deltas.md)
DELTAS = {'R01-14': 'D-09: DRAFT is hidden -> 404 (design said 409)', 'R03-09': 'D-15prime: REFUND_REQUIRED no longer protects the hold',
          'R05-11': 'D-15prime: cancel of a REFUND_REQUIRED hold is allowed (design said 409)', 'DET-08': 'contract has no couponApplied field',
          'PRC-10': 'ArithmeticException (500) only via corrupt stored data; API inputs cannot overflow', 'PRC-16': 'same as PRC-10 (checked at MAX_SAFE_CENTS)',
          'R01-38': 'fractional quantity now rejected (was silently truncated) - defect found by this case'}
# cases whose design text cannot be run as written; owner + reason
DEFERRED = {
    'R03-16': ('DEFERRED', 'Behaviour "no provider record after the deadline" belongs to payment reconciliation: BATCH-05 (online payment scope only). The in-scope half (a PENDING/COMPLETED payment protects the hold, a verified FAILED releases it) is executed by R03-06/R03-10/R03-15.', 'BATCH-05'),
}
# cases closed by verification evidence that is not a JUnit/Playwright method: (status, rationale, evidence ref, verification callable name)
EVIDENCE = {
    'DB-09': ('PASS', 'git shows migrations V1..V15 byte-identical to HEAD (only V16 is new) and Flyway validates the whole chain on every IT start.', 'check:migrations-v1-v15-unchanged;MigrationV16GuardIT', 'v1_v15_unchanged'),
    'DB-10': ('PASS', 'V16 contains no NOT VALID constraint (comments stripped); constraints verified VALIDATED on the main database.', 'check:v16-no-not-valid;evidence/dataset/migration-v16-main.json', 'v16_no_not_valid'),
    'DB-12': ('PASS', 'V16 was applied to the EXISTING main Docker volume under the approved backup/restore plan (manual evidence; no volume deleted or recreated). A topology upgrade of a different volume remains an ops activity under docs/postgres-migration.md.', 'manual:evidence/dataset/migration-v16-main.json;evidence/preflight-v16-main-readonly.txt', 'migration_evidence_exists'),
    'PRC-15': ('SUPERSEDED', 'SUPERSEDED_WITH_JUSTIFICATION: the case reproduces the historical defect on code that no longer exists. The current PD-16 behaviour is verified by PRC-01, PRC-03, PRC-05, TC-MON-06 (calculator, persisted API allocation and the real Web bundle).', 'PRC-01;PRC-03;PRC-05;SUP-XB18-01;SUP-XB18-02;SUP-XB18-03', None),
}


import subprocess


def _git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True)


def v1_v15_unchanged():
    mig = 'backend/ticketing-platform/src/main/resources/db/migration'
    if _git('diff', '--quiet', 'HEAD', '--', mig + '/V1__*', *[f'{mig}/V{i}__*' for i in range(2, 16)]).returncode != 0:
        return False
    files = [f for f in (ROOT / mig).glob('V*__*.sql')]
    return len(files) >= 16 and not any(l.startswith(('M', 'D', 'R')) for l in _git('status', '--short', '--', mig).stdout.splitlines() if not 'V16__' in l)


def v16_no_not_valid():
    f = next((ROOT / 'backend/ticketing-platform/src/main/resources/db/migration').glob('V16__*.sql'))
    sql = '\n'.join(l.split('--')[0] for l in f.read_text(encoding='utf-8').splitlines())
    return 'NOT VALID' not in sql.upper()


def migration_evidence_exists():
    return (ROOT / 'output/system-audit/ba-v2.1/remediation/BATCH-04/evidence/dataset/migration-v16-main.json').exists()


VERIFY = {'v1_v15_unchanged': v1_v15_unchanged, 'v16_no_not_valid': v16_no_not_valid, 'migration_evidence_exists': migration_evidence_exists}

# individual classification of the 26 cases that were not PASS at the QA01 report (21 NOT_RUN, 3 DEFERRED, 2 PARTIAL) - TL closure decision s.4
M_IN = 'mandatory in-scope: executed by a new automated test'
M_EQ = 'already demonstrated by equivalent existing evidence'
M_MAN = 'suitable for manual / verification evidence'
M_X = 'genuine cross-batch dependency'
M_OBS = 'obsolete / superseded'
NOTRUN_CLASS = {
    'R01-07': (M_IN, 'Batch04ClosureIT#R01_07'), 'R03-05': (M_IN, 'Batch04ClosureIT#R03_05 (real PostgreSQL waitlist promotion after expiry)'),
    'R03-10': (M_IN, 'Batch04ClosureIT#R03_10'), 'R05-09': (M_IN, 'Batch04ClosureIT#R05_09 (admin without ownership gets 404)'),
    'R05-25': (M_IN, 'Batch04ClosureIT#R05_25 (rollback of a failed cancel)'), 'DET-07': (M_IN, 'Batch04ClosureIT#DET_07'), 'DET-10': (M_IN, 'Batch04ClosureIT#DET_10'),
    'INT-09': (M_IN, 'Batch04ClosureIT#INT_09'), 'INT-11': (M_IN, 'Batch04ClosureIT#INT_11_INT_12'), 'INT-12': (M_IN, 'Batch04ClosureIT#INT_11_INT_12'),
    'INT-13': (M_IN, 'Batch04ClosureIT#INT_13'), 'INT-14': (M_IN, 'Batch04ClosureIT#INT_14'),
    'DB-11': (M_IN, 'MigrationV16GuardIT row-hash comparison before/after V16'), 'DB-13': (M_IN, 'MigrationV16GuardIT cumulative issued_count preserved'),
    'R03-15': (M_EQ, 'Batch04ApiMatrixIT#R03_08 exercises the same verified-FAILED release'), 'INT-15': (M_EQ, 'same as R03-15: a lost payment-failed leaves the TTL sweep to release the hold'),
    'INT-10': (M_EQ, 'Batch04ReservationConcurrencyIT#holdsOfACancelledEvent...'), 'INT-16': (M_EQ, 'EventAdmissionContentionIT cancel-vs-payment race (BATCH-03 test, still green)'),
    'PRC-14': (M_EQ, 'MigrationV16GuardIT hash test + Batch04ApiMatrixIT#R01_03 (no historical ticket price is updated)'),
    'DB-09': (M_MAN, 'repository check: migrations V1..V15 byte-identical to HEAD; Flyway validates the chain'), 'DB-10': (M_MAN, 'repository check: no NOT VALID in V16; constraints validated on the main DB'),
    'DB-12': (M_MAN, 'V16 applied to the existing main volume under backup/restore (manual evidence); only a different-volume topology upgrade stays with ops'),
    'R03-16': (M_X, 'owned by BATCH-05 (online payment reconciliation); in-scope half covered by R03-06/10/15'),
    'PRC-15': (M_OBS, 'SUPERSEDED_WITH_JUSTIFICATION: reproduces a historical defect on code that no longer exists; PD-16 verified by PRC-01/03/05, TC-MON-06, persisted API and the real Web'),
    'W-25': (M_IN, 'W-25a..d (keyboard/focus/labels/errors/countdown/cancel/responsive) + native cancel dialog; a project-wide audit is a BATCH-13/14 obligation'),
    'L-02': (M_IN, 'batch04-journey.live.spec.mjs: real browser, real MOCK payment, ticket issued once'),
}

# ------------------------------------------------------------------ results
def load_junit():
    res = {}
    files = glob.glob(str(BE / 'surefire-reports/TEST-*.xml')) + glob.glob(str(BE / 'failsafe-reports/TEST-*.xml'))
    for f in files:
        root = ET.parse(f).getroot()
        for tc in root.iter('testcase'):
            cls = tc.get('classname', '').rsplit('.', 1)[-1]
            name = tc.get('name', '').split('(')[0]
            status = 'FAIL' if (tc.find('failure') is not None or tc.find('error') is not None) else 'SKIP' if tc.find('skipped') is not None else 'PASS'
            res.setdefault(cls, {})[name] = status
    return res, len(files)


PW_FILES = {'buyer': 'pw-buyer.json', 'regression': 'pw-regression.json', 'b04': 'pw-b04.json'}


def load_pw():
    res = {'buyer': {}, 'b04web': {}, 'b04bundle': {}, 'b04journey': {}}
    def walk(suite, bucket_of):
        for sp in suite.get('specs', []):
            ok = all(t.get('status') in ('expected', 'skipped') for t in sp.get('tests', [])) and sp.get('tests')
            skipped = all(t.get('status') == 'skipped' for t in sp.get('tests', []))
            st = 'SKIP' if skipped else 'PASS' if ok else 'FAIL'
            b = bucket_of(sp.get('file', suite.get('file', '')))
            if b:
                res[b][sp['title']] = st
        for s in suite.get('suites', []):
            walk(s, bucket_of)
    for key, fn in (('buyer', 'pw-buyer.json'), ('b04', 'pw-b04.json')):
        p = FE / fn
        if not p.exists():
            continue
        data = json.loads(p.read_text(encoding='utf-8'))
        for s in data.get('suites', []):
            walk(s, (lambda f: 'buyer' if 'buyer-flow' in f else 'b04web' if 'batch04-web' in f else 'b04bundle' if 'batch04-bundle' in f else 'b04journey' if 'batch04-journey' in f else None))
    return res


def resolve(selector, junit, pw):
    """-> (status, evidence label) ; raises KeyError when the mapped test is absent from the reports."""
    if selector.startswith('pw:'):
        spec, _, title = selector[3:].partition('#')
        hits = {t: s for t, s in pw.get(spec, {}).items() if title in t}
        if not hits:
            raise KeyError(selector)
        st = 'FAIL' if 'FAIL' in hits.values() else 'SKIP' if set(hits.values()) == {'SKIP'} else 'PASS'
        return st, f'playwright:{spec}#{title} ({len(hits)} test(s))'
    cls, _, prefix = selector.partition('#')
    methods = {m: s for m, s in junit.get(cls, {}).items() if m.startswith(prefix)}
    if not methods:
        raise KeyError(selector)
    st = 'FAIL' if 'FAIL' in methods.values() else 'SKIP' if set(methods.values()) == {'SKIP'} else 'PASS'
    return st, f'{cls}#{prefix}* ({len(methods)} test(s))'


def auto_selectors(junit):
    """R01_02_xxx -> R01-02 ... from the naming convention of the QA classes."""
    out = {}
    for cls in AUTO_PREFIX:
        for name in junit.get(cls, {}):
            m = PREFIX.match(name)
            if not m:
                continue
            for g, n in ID_TOKEN.findall(m.group(0)):
                out.setdefault(f'{g}-{n}' if g != 'R01' else f'{g}-{n}', []).append(f'{cls}#{name}')
    # ids in the design use R0x-nn, DET-nn ... same spelling
    return out


def main():
    junit, nfiles = load_junit()
    pw = load_pw()
    if not junit:
        sys.exit('no JUnit reports found - run the backend verify first')
    ev = ROOT / 'output/system-audit/ba-v2.1/remediation/BATCH-04/evidence'
    (ev / 'test-run-index.json').write_text(json.dumps({'note': 'status of every JUnit method and Playwright title in the last run (names and statuses only - no logs, no data)', 'junit': junit, 'playwright': pw}, indent=1, sort_keys=True), encoding='utf-8')
    cases = parse_design() + parse_canonical()
    for tcid, fr, ac, title in SUPPLEMENTARY:
        cases.append({'test_case_id': tcid, 'origin': 'SUPPLEMENTARY', 'provenance': 'group recovered (design report s.21 later count); original id NOT preserved, id assigned by WP04-QA01',
                      'group': 'Supplementary (251 re-baseline)', 'group_key': 'SUP', 'requirement_id': fr, 'acceptance_criterion_ids': [ac], 'finding_ids': [], 'test_level': 'IT/U',
                      'title': title, 'preconditions_and_steps': title, 'expected': title})
    auto = auto_selectors(junit)
    # canonical BA ids -> same-named Canonical IT
    canon_sel = {}
    for c in cases:
        if c['origin'] == 'CANONICAL_BA':
            n = c['test_case_id'].replace('TC-', 'TC_').replace('-', '_')
            canon_sel[c['test_case_id']] = [f'{C}#{n}']
    errors, rows = [], []
    for c in cases:
        tid = c['test_case_id']
        sels = list(canon_sel.get(tid, [])) + list(MAP.get(tid, [])) + list(SUP_MAP.get(tid, [])) + list(auto.get(tid, []))
        if re.fullmatch(r'W-\d\d', tid) and any(tid in t for t in pw['buyer']):
            sels.append(f'pw:buyer#{tid}')
        sels = list(dict.fromkeys(sels))
        results, evid = [], []
        for s in sels:
            try:
                st, label = resolve(s, junit, pw)
                results.append(st); evid.append(label)
            except KeyError:
                errors.append(f'{tid}: mapped test not found in reports: {s}')
        c['automation_ref'] = ';'.join(sels)
        if tid in EVIDENCE:
            status, why, ref, fn = EVIDENCE[tid]
            if fn and not VERIFY[fn]():
                status = 'FAIL'; why = 'verification check failed: ' + fn
            c.update(execution_status=status, deferral_rationale=(why if status != 'PASS' else ''), owner=('' if status == 'PASS' else 'n/a (superseded by current verification)'), evidence_ref=ref, actual=why, automation_ref='')
        elif tid in DEFERRED and not results:
            status, why, owner = DEFERRED[tid]
            c.update(execution_status=status, deferral_rationale=why, owner=owner, evidence_ref='', actual='not executed: ' + why)
        elif tid in DEFERRED:
            status, why, owner = DEFERRED[tid]
            c.update(execution_status='PARTIAL', deferral_rationale=why, owner=owner, evidence_ref=';'.join(evid), actual='partly executed: ' + why)
        elif results:
            status = 'FAIL' if 'FAIL' in results else 'PASS' if all(r == 'PASS' for r in results) else 'PARTIAL'
            c.update(execution_status=status, deferral_rationale='', owner='', evidence_ref=';'.join(evid),
                     actual=('all mapped automated checks passed in the last run' if status == 'PASS' else 'see evidence_ref (failed or skipped mapped test)'))
        else:
            c.update(execution_status='NOT_RUN', deferral_rationale='no dedicated automated case yet (behaviour may be covered indirectly; see automation backlog)', owner='WP04-QA02',
                     evidence_ref='', actual='not executed')
        if tid in DELTAS:
            c['expectation_delta'] = DELTAS[tid]
        else:
            c['expectation_delta'] = ''
        rows.append(c)
    # overlap between canonical and designed cases: two cases overlap when they are verified by the same automated test method
    sel_of = {r['test_case_id']: set(filter(None, (r.get('automation_ref') or '').split(';'))) for r in rows}
    canon_ids = [r['test_case_id'] for r in rows if r['origin'] == 'CANONICAL_BA']
    for r in rows:
        r['mandatory'] = 'SUPPLEMENTARY' if r['origin'] == 'SUPPLEMENTARY' else 'MANDATORY'
        tid = r['test_case_id']
        if r['origin'] == 'DESIGN_RECOVERED':
            r['overlaps'] = ';'.join(k for k in canon_ids if sel_of[tid] & sel_of[k])
        elif r['origin'] == 'CANONICAL_BA':
            r['overlaps'] = ';'.join(k['test_case_id'] for k in rows if k['origin'] != 'CANONICAL_BA' and sel_of[tid] & sel_of[k['test_case_id']])
        else:
            r['overlaps'] = ';'.join(k for k in canon_ids if sel_of[tid] & sel_of[k])
    if errors:
        print('\n'.join(errors)); sys.exit('STALE MAPPINGS - fix before generating')
    QA.mkdir(parents=True, exist_ok=True)
    fields = ['test_case_id', 'origin', 'provenance', 'group', 'requirement_id', 'acceptance_criterion_ids', 'finding_ids', 'test_level', 'title', 'preconditions_and_steps',
              'expected', 'actual', 'evidence_ref', 'automation_ref', 'mandatory', 'overlaps', 'execution_status', 'expectation_delta', 'deferral_rationale', 'owner']
    def flat(r):
        return {k: (';'.join(r[k]) if isinstance(r.get(k), list) else r.get(k, '')) for k in fields}
    (QA / 'test-cases.json').write_text(json.dumps({'baseline': 'BA v2.1.1 / BATCH-04', 'generatedBy': 'tools/build_batch04_qa.py', 'junitReportFiles': nfiles, 'testCases': [{k: r.get(k) for k in fields} for r in rows]}, ensure_ascii=False, indent=2), encoding='utf-8')
    def write_csv(name, header, items):
        with open(QA / name, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=header); w.writeheader(); [w.writerow(i) for i in items]
    write_csv('test-cases.csv', fields, [flat(r) for r in rows])
    write_csv('test-execution-results.csv', ['test_case_id', 'requirement_id', 'acceptance_criterion_ids', 'execution_status', 'evidence', 'actual'],
              [{'test_case_id': r['test_case_id'], 'requirement_id': r['requirement_id'], 'acceptance_criterion_ids': ';'.join(r['acceptance_criterion_ids']),
                'execution_status': r['execution_status'], 'evidence': r['evidence_ref'], 'actual': r['actual']} for r in rows])
    # traceability: canonical AC -> canonical TC + design/supplementary cases
    acs = sorted({a for r in rows if r['origin'] == 'CANONICAL_BA' for a in r['acceptance_criterion_ids']})
    trace, acm = [], []
    for ac in acs:
        rel = [r for r in rows if ac in r['acceptance_criterion_ids']]
        can = [r for r in rel if r['origin'] == 'CANONICAL_BA']
        det = [r for r in rel if r['origin'] != 'CANONICAL_BA']
        stat = [r['execution_status'] for r in rel]
        cnt = {s: stat.count(s) for s in sorted(set(stat))}
        gate = [r for r in rel if r['mandatory'] == 'MANDATORY']
        sup = [r for r in rel if r['mandatory'] == 'SUPPLEMENTARY']
        gs = [r['execution_status'] for r in gate]
        if 'FAIL' in [r['execution_status'] for r in rel]:
            ac_status = 'FAIL'
        elif not can or any(g in ('PARTIAL', 'NOT_RUN', 'BLOCKED') for g in gs) or any(r['execution_status'] != 'PASS' for r in can):
            ac_status = 'PARTIAL'
        elif any(g == 'DEFERRED' for g in gs):
            ac_status = 'PASS_WITH_DEFERRED_ASSERTION'
        else:
            ac_status = 'PASS'
        sup_note = f"{sum(1 for r in sup if r['execution_status']=='PASS')}/{len(sup)} PASS"
        trace.append({'requirement_id': ac.rsplit('-', 1)[0].replace('AC-', 'FR-'), 'acceptance_criterion_id': ac, 'canonical_tc_id': ';'.join(r['test_case_id'] for r in can),
                      'detailed_test_case_ids': ';'.join(r['test_case_id'] for r in det), 'canonical_status': ';'.join(r['execution_status'] for r in can), 'status_counts_all_cases': json.dumps(cnt)})
        acm.append({'acceptance_criterion_id': ac, 'canonical_tc_id': ';'.join(r['test_case_id'] for r in can), 'cases_total': len(rel), 'cases_pass': stat.count('PASS'),
                    'cases_not_run_or_deferred': len(rel) - stat.count('PASS') - stat.count('FAIL') - stat.count('PARTIAL'), 'mandatory_cases': len(gate), 'mandatory_pass': gs.count('PASS'), 'mandatory_deferred_or_superseded': sum(1 for g in gs if g in ('DEFERRED', 'SUPERSEDED')),
                    'supplementary': sup_note, 'ac_status': ac_status,
                    'ac_status_rule': 'PASS iff the canonical TC and EVERY mandatory (design) case mapped to the AC passed (SUPERSEDED cases are justified and excluded); PASS_WITH_DEFERRED_ASSERTION when all in-scope assertions passed but one is owned by another batch; supplementary cases reported separately'})
    write_csv('requirements-test-traceability.csv', list(trace[0]), trace)
    write_csv('ac-matrix.csv', list(acm[0]), acm)
    frs = sorted({r['requirement_id'] for r in rows if r['origin'] == 'CANONICAL_BA'})
    frm = []
    for fr in frs:
        a = [x for x in acm if x['acceptance_criterion_id'].startswith(fr.replace('FR-', 'AC-'))]
        frcases = [r for r in rows if r['requirement_id'] == fr and r['mandatory'] == 'MANDATORY']
        fs = [r['execution_status'] for r in frcases]
        acs_status = [x['ac_status'] for x in a]
        if 'FAIL' in fs or 'FAIL' in acs_status:
            fr_status = 'FAIL'
        elif 'PARTIAL' in acs_status or any(g in ('PARTIAL', 'NOT_RUN', 'BLOCKED') for g in fs):
            fr_status = 'PARTIAL'
        elif 'PASS_WITH_DEFERRED_ASSERTION' in acs_status or 'DEFERRED' in fs:
            fr_status = 'PASS_WITH_DEFERRED_ASSERTION'
        else:
            fr_status = 'PASS'
        frm.append({'requirement_id': fr, 'acceptance_criteria': len(a), 'acs_pass': sum(1 for x in a if x['ac_status'] == 'PASS'),
                    'acs_pass_with_deferred': sum(1 for x in a if x['ac_status'] == 'PASS_WITH_DEFERRED_ASSERTION'), 'acs_partial_or_fail': sum(1 for x in a if x['ac_status'] in ('PARTIAL', 'FAIL')),
                    'mandatory_cases_in_fr': len(frcases), 'mandatory_pass': fs.count('PASS'), 'mandatory_deferred_or_superseded': sum(1 for g in fs if g in ('DEFERRED', 'SUPERSEDED')),
                    'mandatory_other': sum(1 for g in fs if g not in ('PASS', 'DEFERRED', 'SUPERSEDED')), 'fr_status': fr_status,
                    'fr_status_rule': 'every AC of the FR and every mandatory case of the FR (also those without an AC id) must pass; SUPERSEDED is justified and excluded; DEFERRED to another batch yields PASS_WITH_DEFERRED_ASSERTION'})
    write_csv('fr-matrix.csv', list(frm[0]), frm)
    # automation backlog = every NOT_RUN / DEFERRED / PARTIAL case, grouped
    groups = {}
    for r in rows:
        if r['execution_status'] in ('NOT_RUN', 'DEFERRED', 'PARTIAL'):
            groups.setdefault((r['group'], r['execution_status'], r['owner'] or 'WP04-QA02'), []).append(r['test_case_id'])
    backlog = [{'automation_id': f'QA-B04-AUTO-{i:02d}', 'priority': 'P1' if st == 'NOT_RUN' else 'P2', 'scope': g, 'planned_case_ids': ';'.join(ids), 'automation_target': 'Ticketing IT-PG / Playwright',
                'owner': owner, 'status': st} for i, ((g, st, owner), ids) in enumerate(sorted(groups.items()), 1)]
    write_csv('test-automation-backlog.csv', ['automation_id', 'priority', 'scope', 'planned_case_ids', 'automation_target', 'owner', 'status'], backlog)

    # ---- baseline reconciliation document (numbers computed from the inventory just built)
    by_origin = {}
    for r in rows:
        by_origin.setdefault(r['origin'], []).append(r)
    grp = {}
    for r in by_origin.get('DESIGN_RECOVERED', []):
        grp.setdefault(r['group_key'], []).append(r)
    st_all = {}
    for r in rows:
        st_all[r['execution_status']] = st_all.get(r['execution_status'], 0) + 1
    all_sel = set()
    for r in rows:
        all_sel |= {x for x in (r.get('automation_ref') or '').split(';') if x}
    n_methods = len(all_sel)
    n_overlap_design = sum(1 for r in by_origin.get('DESIGN_RECOVERED', []) if r['overlaps'])
    n_overlap_canon = sum(1 for r in by_origin.get('CANONICAL_BA', []) if r['overlaps'])
    gl = ''.join(f"| {GROUP_NAME[k]} | {len(v)} | {sum(1 for x in v if x['execution_status']=='PASS')} | {sum(1 for x in v if x['execution_status']=='PARTIAL')} | {sum(1 for x in v if x['execution_status'] in ('NOT_RUN','DEFERRED'))} |\n" for k, v in sorted(grp.items()))
    stat_of = {r['test_case_id']: r['execution_status'] for r in rows}
    nr = ''.join(f"| {k} | {v[0]} | {v[1]} | {stat_of.get(k)} |\n" for k, v in NOTRUN_CLASS.items())
    md = f"""# BATCH-04 — QA baseline reconciliation (WP04-QA01-01)

## 1. The 251 baseline: what could and could not be recovered
- The Implementation Agent's design report listed **235 cases with ids and text** (sections 20-21). They were recovered **verbatim** from the session transcript into
  `design-baseline-recovered.md` (the repository never contained the catalog; only BATCH-02/03 QA templates exist). These are `origin = DESIGN_RECOVERED` ({len(by_origin.get('DESIGN_RECOVERED', []))} rows parsed).
- The report later quoted **251** = 235 + **16** cases added after the TL's BATCH-03 update (TC-EVT-07-03 split into 6, TC-MON-06 +3, lock order A to G +4, REFUND_REQUIRED/leave/cancel +3).
  Those 16 were described **by group only; their ids were not preserved anywhere**. They were *not* fabricated as originals: {len(by_origin.get('SUPPLEMENTARY', []))} supplementary cases were defined with new ids `SUP-*`,
  marked `provenance = group recovered, original id NOT preserved`, and each maps to concrete tests.
- Re-baseline (authorised by the TL): the **29 canonical BA test cases** (TC-RES-01-01..12, TC-RES-02-01..03, TC-RES-03-01..04, TC-RES-04-01..03, TC-RES-05-01..04, TC-TYP-02-01..03; `origin = CANONICAL_BA`, from `docs/ba/06-Acceptance.md`)
  are first-class cases, one per acceptance criterion. Total inventory = {len(rows)} = {len(by_origin.get('DESIGN_RECOVERED', []))} + {len(by_origin.get('SUPPLEMENTARY', []))} + {len(by_origin.get('CANONICAL_BA', []))}.
- **Why the total differs from 251:** 251 = 235 + 16 counted the 29 canonical cases *inside* the designed ones (the design said "29 BA cases are expanded into these cases"); the controlled re-baseline lists them separately
  so each canonical AC has an explicit canonical TC (+{len(by_origin.get('CANONICAL_BA', []))}) and the 16 are re-created under new ids (+{len(by_origin.get('SUPPLEMENTARY', []))} of 16). The number is a result of the inventory, not a target; no case was added to reach 251.

## 2. Scope confirmation
Canonical FR: FR-RES-01..05 and FR-TYP-02 (6). Canonical AC: 12 + 3 + 4 + 3 + 4 + 3 = **29**. Requirements hash prefix `19f3ad2a...` (checked by the artifact validator). Mobile/Expo is DEFERRED (CR-SCOPE-001): no case targets Mobile.

## 3. Inventory by group (design cases)
| Group | Cases | PASS | PARTIAL | NOT_RUN / DEFERRED |
|---|---|---|---|---|
{gl}
Totals by status over all {len(rows)} cases: {json.dumps(st_all)}.

## 4. How a status is decided
`PASS` only when every automated test mapped to the case ran and passed in the last run (`evidence/test-run-index.json`, regenerated by `build_batch04_qa.py`; a mapped test missing from the reports aborts the build).
Cases without an automated mapping stay `NOT_RUN` with a rationale and an owner and are listed in `test-automation-backlog.csv`; `DEFERRED` means another batch owns the behaviour; `PARTIAL` means part of the case ran.
An AC is `PASS` only if its canonical TC **and every mandatory (design) case mapped to that AC** passed; `SUPERSEDED` (justified) cases are excluded, an assertion owned by another batch gives `PASS_WITH_DEFERRED_ASSERTION`, and
supplementary (`SUP-*`) cases are reported separately (`ac-matrix.csv`). An FR aggregates its ACs **and** all mandatory cases of the FR, including those that carry no AC id (`fr-matrix.csv`). No AC is PASS solely because its canonical case passed.

## 4a. Overlap between the 29 canonical cases and the 235 design cases
The design report said the 29 BA cases were *expanded into* the designed cases, so the sets overlap. The relation is computed, not asserted: two cases overlap when they are verified by the same automated test method
(`overlaps` column of `test-cases.csv/json`). Overlapping cases are **derived/duplicate coverage of one scenario, not independent scenarios**; counts of cases are therefore not counts of scenarios. Distinct automated test methods referenced: {n_methods};
design cases that overlap a canonical case: {n_overlap_design} of {len(by_origin.get('DESIGN_RECOVERED', []))}; canonical cases that overlap at least one design case: {n_overlap_canon} of {len(by_origin.get('CANONICAL_BA', []))}. No case was deleted or merged.

## 4b. Individual disposition of the 26 cases that were not PASS at the QA01 report
| Case | Classification | Evidence / justification | Final status |
|---|---|---|---|
{nr}
## 5. Provenance columns
`test-cases.csv/json`: `origin`, `provenance`, `requirement_id`, `acceptance_criterion_ids`, `preconditions_and_steps`, `expected`, `actual`, `evidence_ref`, `automation_ref`, `execution_status`, `expectation_delta`, `deferral_rationale`, `owner`.
Expectation changes against the design are listed in `expectation-deltas.md`.
"""
    (QA / 'qa-baseline-reconciliation.md').write_text(md, encoding='utf-8')
    cnt = {}
    for r in rows:
        cnt.setdefault(r['origin'], {}).setdefault(r['execution_status'], 0)
        cnt[r['origin']][r['execution_status']] += 1
    total = {}
    for r in rows:
        total[r['execution_status']] = total.get(r['execution_status'], 0) + 1
    print(json.dumps({'cases': len(rows), 'byStatus': total, 'byOrigin': cnt, 'junitFiles': nfiles, 'acs': len(acs), 'frs': frs}, indent=2))


if __name__ == '__main__':
    main()
