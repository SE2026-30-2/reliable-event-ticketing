"""BATCH-02 execution matrices (FR -> AC -> TC, and test -> TC), built ONLY from recorded execution results.

PASS rules (nothing is defaulted to PASS):
  * every TC starts NOT_RUN;
  * a TC is PASS only if it has >=1 mapped evidence item AND every mapped item resolved to a test that actually
    passed in a recorded run (Playwright JSON reports, Maven surefire XML) or to an existing manual-live evidence file;
  * a mapped Playwright test must either self-identify the TC/AC in its title (ranges such as "10-03 / 11-02" are
    expanded) or carry an explicit assertion note in M; otherwise the TC is FAIL ("unjustified mapping");
  * a mapped test that is missing, skipped, or failed -> FAIL; an unmapped TC stays NOT_RUN;
  * DEFERRED is explicit (DEFERRED dict) and never counts as PASS; an AC is PASS only if all of its TCs are PASS and
    it has no recorded PARTIAL reason.
Playwright reports are applied in order; a later report supersedes an earlier one for the same (file, title).
Run:  python build_matrix.py   (from any directory; reads docs/ and the reports next to this file)."""
import csv, collections, datetime, glob, hashlib, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *['..'] * 6))
REPORTS = ['playwright-final.json', 'playwright-closeout.json', 'playwright-dependency.json']
SHORT = {'AU': 'batch02-auth.live.spec.mjs', 'SA': 'batch02-session-admin.live.spec.mjs', 'PG': 'batch02-pg-isolated.live.spec.mjs',
         'W8': 'batch02-web08.live.spec.mjs', 'AM': 'batch02-api-matrix.live.spec.mjs', 'PY': 'batch02-payment-gate.live.spec.mjs',
         'CA': 'batch02-created-at.live.spec.mjs', 'PC': 'batch02-password-compat.live.spec.mjs'}

tests = {}   # (file,title) -> (status, report)
def walk(s, rep):
    for sp in s.get('specs', []):
        for t in sp['tests']:
            r = t['results'][-1] if t['results'] else {}
            tests[(os.path.basename(sp.get('file', '')), sp['title'])] = (r.get('status', t.get('status')), rep)
    for c in s.get('suites', []): walk(c, rep)
for rep in REPORTS:
    for s in json.load(open(os.path.join(HERE, rep), encoding='utf-8'))['suites']: walk(s, rep)

sure = {}    # surefire class -> (tests, failed)
maven_total = collections.Counter(); maven_failed = collections.Counter()
for mod in ('backend/identity-service', 'backend/ticketing-platform'):
    for x in glob.glob(os.path.join(ROOT, mod, 'target/surefire-reports/TEST-*.xml')):
        import xml.etree.ElementTree as ET
        r = ET.parse(x).getroot()
        m = [r.get('name'), r.get('tests'), r.get('errors'), r.get('failures')]
        maven_total[mod.split('/')[-1]] += int(m[1]); maven_failed[mod.split('/')[-1]] += int(m[2]) + int(m[3])
        sure[m[0].split('.')[-1]] = (int(m[1]), int(m[2]) + int(m[3]), mod.split('/')[-1])

def ids(title):
    out = set()
    for mm in re.finditer(r'(\d\d)-(\d\d)((?:\s*/\s*\d\d(?!-))*)', title):
        out.add((mm[1], mm[2]))
        out.update((mm[1], n) for n in re.findall(r'\d\d', mm[3]))
    return out

# TC -> [(code, title-substring, assertion note or None)]. code U = Maven class. Notes are required where the title does not name the TC/AC.
M = {
 'TC-IDN-01-01': [('AM', '01-01 / 01-06', None), ('AU', 'register -> captured mail', 'register via UI+API creates the account; captured verification mail proves creation')],
 'TC-IDN-01-02': [('AU', 'AC-IDN-01-02/01-03', None)], 'TC-IDN-01-03': [('AU', 'AC-IDN-01-03/07', None)],
 'TC-IDN-01-04': [('AU', 'AC-IDN-01-04/05/07', None)], 'TC-IDN-01-05': [('AU', 'AC-IDN-01-04/05/07', None)],
 'TC-IDN-01-06': [('AM', '01-01 / 01-06', None)], 'TC-IDN-01-07': [('AU', 'AC-IDN-01-04/05/07', None)],
 'TC-IDN-02-01': [('AU', 'AC-IDN-02-01/02/03/04', None)], 'TC-IDN-02-02': [('AU', 'AC-IDN-02-01/02/03/04', None)],
 'TC-IDN-02-03': [('AU', 'AC-IDN-02-01/02/03/04', None), ('PG', 'FINAL-03: concurrent wrong', 'concurrent wrong passwords lock exactly once, no 5xx, one ACCOUNT_LOCKOUT event')],
 'TC-IDN-02-04': [('AU', 'AC-IDN-02-01/02/03/04', None)],
 'TC-IDN-02-05': [('PG', 'TC-IDN-02-05', None)], 'TC-IDN-02-06': [('PG', 'AC-IDN-02-06/07', None)], 'TC-IDN-02-07': [('PG', 'AC-IDN-02-06/07', None)],
 'TC-IDN-02-08': [('PG', 'TC-IDN-02-08/09', None)], 'TC-IDN-02-09': [('PG', 'TC-IDN-02-08/09', None)], 'TC-IDN-02-10': [('PG', 'TC-IDN-02-10', None)],
 'TC-IDN-03-01': [('SA', 'AC-IDN-03-01/02', None), ('AM', 'TC-IDN-11-01', 'role grant is visible in the JWT only after refresh rotation (current role state)')],
 'TC-IDN-03-02': [('SA', 'AC-IDN-03-01/02', None), ('AM', 'TC-IDN-03-02', None)],
 'TC-IDN-03-03': [('PG', 'refresh token used concurrently', 'exactly one concurrent rotation wins, one new token row, replays 401')],
 'TC-IDN-04-01': [('SA', 'AC-IDN-04-01/02', None)], 'TC-IDN-04-02': [('SA', 'AC-IDN-04-01/02', None)],
 'TC-IDN-04-03': [('AM', 'TC-IDN-04-03/04', None)], 'TC-IDN-04-04': [('AM', 'TC-IDN-04-03/04', None)], 'TC-IDN-04-05': [('SA', 'AC-IDN-04-05', None)],
 'TC-IDN-05-01': [('AU', 'register -> captured mail', 'captured mail token verifies the email; emailVerified becomes true')],
 'TC-IDN-05-02': [('AU', 'AC-IDN-05-02', None)],
 'TC-IDN-05-03': [('AU', 'register -> captured mail', 'replay of the consumed verification token is rejected (400)'), ('PG', 'reset and verification tokens', 'verification token single-use under concurrency')],
 'TC-IDN-06-01': [('AU', 'AC-IDN-06-01/02', None)], 'TC-IDN-06-02': [('AU', 'AC-IDN-06-01/02', None)], 'TC-IDN-06-03': [('PG', 'TC-IDN-06-03', None)],
 'TC-IDN-07-01': [('AU', 'forgot -> mail -> reset', 'known email -> 204 and exactly one captured reset mail')],
 'TC-IDN-07-02': [('AM', 'TC-IDN-07-02/03', None)],
 'TC-IDN-07-03': [('AM', 'TC-IDN-07-02/03', None), ('PG', 'IP throttle', '6th request per window -> 429 and recovery after the window')],
 'TC-IDN-08-01': [('AM', 'TC-IDN-08-01', None)], 'TC-IDN-08-02': [('AU', 'AC-IDN-08-02/04', None)],
 'TC-IDN-08-03': [('AU', 'forgot -> mail -> reset', 'replay of the consumed reset token -> 400, password and new session unchanged')],
 'TC-IDN-08-04': [('AU', 'AC-IDN-08-02/04', None)],
 'TC-IDN-08-05': [('PG', 'reset and verification tokens', 'two concurrent reset consumes -> exactly one 204 and one 400')],
 'TC-IDN-08-06': [('AM', 'TC-IDN-08-06 / PASSWORD-03', None), ('AU', 'forgot -> mail -> reset', 'out-of-bounds newPassword -> 400 and token still usable')],
 'TC-IDN-08-07': [('AU', 'forgot -> mail -> reset', 'prior refresh token rejected after reset'), ('PG', 'reset and verification tokens', 'reset revokes all prior sessions')],
 'TC-IDN-09-01': [('SA', 'AC-IDN-09-01', None), ('CA', 'self-profile keeps six fields', 'GET /me returns exactly id,email,fullName,roles,status,emailVerified')],
 'TC-IDN-09-02': [('AM', 'TC-IDN-09-02/03', None)], 'TC-IDN-09-03': [('AM', 'TC-IDN-09-02/03', None)],
 'TC-IDN-10-01': [('SA', 'AC-IDN-10-01/02/03', None), ('SA', 'Web list', 'Web list shows total, names, page size, last page, filters and the "Tham gia" column'), ('CA', 'admin list/detail expose the real persisted createdAt', 'admin list/detail return DB-backed ISO createdAt for every row'), ('CA', 'Web: Admin User List keeps', 'Web list keeps the Tham gia column with dd/MM/yyyy (Asia/Ho_Chi_Minh) equal to the API value and the detail shows it')],
 'TC-IDN-10-02': [('SA', 'AC-IDN-10-01/02/03', None)], 'TC-IDN-10-03': [('AM', 'TC-IDN-10-03', None)],
 'TC-IDN-11-01': [('AM', 'TC-IDN-11-01', None), ('SA', 'AC-IDN-11-01 / 12-01', None)], 'TC-IDN-11-02': [('AM', 'TC-IDN-10-03 / 11-02', None)],
 'TC-IDN-11-03': [('PG', 'last ACTIVE ADMIN', 'demoting the only ACTIVE ADMIN -> 409, role and audit unchanged')],
 'TC-IDN-11-04': [('SA', 'stale ADMIN JWT', 'JWT issued before role revocation gets 403 on the admin API')],
 'TC-IDN-11-05': [('PG', 'TC-IDN-02-10 / 11-05 / 12-05', None), ('PG', 'concurrent mutual lock', 'two concurrent mutual locks never leave zero ACTIVE ADMIN')],
 'TC-IDN-12-01': [('SA', 'AC-IDN-11-01 / 12-01', None)], 'TC-IDN-12-02': [('AM', 'TC-IDN-10-03 / 11-02 / 12-02', None)],
 'TC-IDN-12-03': [('SA', 'AC-IDN-02-03 / 12-03', None), ('PY', 'locked account', 'old JWT of a LOCKED account -> 403 and nothing created')],
 'TC-IDN-12-04': [('PG', 'last ACTIVE ADMIN', 'locking the only ACTIVE ADMIN -> 409, account stays ACTIVE')],
 'TC-IDN-12-05': [('PG', 'TC-IDN-02-10 / 11-05 / 12-05', None)],
 'TC-PAY-09-01': [('SA', 'COMPLETED and FAILED', 'ADMIN reads COMPLETED and FAILED MOCK payments by reservation and payment id; DB snapshot unchanged'),
                  ('U', 'AdminPaymentControllerTest', None), ('U', 'GetAdminPaymentApplicationServiceTest', None)],
 'TC-PAY-09-02': [('SA', 'stale ADMIN session is rejected in the Web lookup', 'role revoked after login -> lookup rejected, payment not shown'),
                  ('SA', 'stale ADMIN JWT', 'stale ADMIN JWT -> 403 on the payment lookup API'), ('U', 'AdminPaymentControllerTest', None), ('U', 'CurrentAuthoritySecurityTest', None)],
 'TC-PAY-09-03': [('SA', 'invalid input, unknown id', 'malformed UUID and unknown id reported; no provider call'), ('U', 'AdminPaymentControllerTest', None)],
 'TC-IDN-TOKEN-01': [('PG', 'TC-IDN-TOKEN-01', None)],
 'TC-IDN-TOKEN-02': [('PG', 'reset and verification tokens', 'two concurrent verification consumes -> exactly one success')],
 'TC-IDN-LOCKOUT-01': [('PG', 'FINAL-03: concurrent wrong', 'no lost failed-login increments under concurrency')],
 'TC-IDN-LOCKOUT-02': [('PG', 'TC-IDN-LOCKOUT-02', None)],
 'TC-IDN-LOCKOUT-03': [('PG', 'AC-IDN-02-06/07', 'final ACTIVE ADMIN throttled (429 + Retry-After), never locked')],
 'TC-IDN-ADMIN-AUDIT-01': [('PG', 'lock revokes every refresh', 'role/status changes persist actor, target, action and before/after sets'), ('PG', 'last ACTIVE ADMIN', 'rejected change leaves no audit row')],
 'TC-IDN-ADMIN-AUDIT-02': [('PG', 'FINAL-02', 'trigger-injected audit insert failure rolls back role and status mutations incl. session revocation')],
 'TC-IDN-AUTH-01': [('AM', 'TC-IDN-AUTH-01', None), ('U', 'CurrentAuthorityEndpointSecurityTest', None)],
 'TC-IDN-AUTH-02': [('U', 'CurrentAuthorityControllerTest', None), ('U', 'CurrentAuthorityEndpointSecurityTest', None)],
 'TC-IDN-AUTH-03': [('U', 'CatalogWriteStaleAuthorityTest', None), ('U', 'CurrentAuthoritySecurityTest', None), ('U', 'PaymentInitiationVerificationTest', None), ('M', 'stale-authority-live.json', None)],
 'TC-IDN-LOGOUT-01': [('SA', 'AC-IDN-04-05', None)],
 'TC-IDN-LOGOUT-02': [('SA', 'logout during an in-flight refresh', 'logout racing a pending refresh leaves no usable session'), ('SA', 'logout in another tab', 'second-tab logout invalidates the first'), ('W8', 'TC-IDN-LOGOUT-02', None)],
 'TC-IDN-CLIENT-01': [('AM', 'TC-IDN-CLIENT-01', None)],
 'TC-IDN-PASSWORD-01': [('U', 'PasswordEncoderTest', None), ('PC', 'existing Argon2id hashes', 'live: existing Argon2id hashes of 15 dataset accounts verify and wrong passwords get 401 (Bouncy Castle 1.87)'), ('PC', 'legacy BCrypt hash still logs in', 'live: raw legacy BCrypt logs in, wrong password never migrates, success migrates to Argon2id and re-verifies')],
 'TC-IDN-PASSWORD-02': [('AU', 'AC-IDN-01-04/05/07', 'register accepts 8..128 code points and rejects 7/129, in UI and backend'), ('AU', 'AC-IDN-01-03/07', 'boundary values agree between browser and backend'), ('PC', 'new hashes are Argon2id', 'live: 8 and 128 code points accepted, 7 and 129 rejected, Unicode password round-trips')],
 'TC-IDN-PASSWORD-03': [('AM', 'TC-IDN-08-06 / PASSWORD-03', None), ('U', 'PasswordEncoderTest', None)],
}
MANUAL = {'stale-authority-live.json': 'evidence/stale-authority-live.json (manual live script: stale ADMIN/ORGANIZER JWT 403 and Identity-outage 503 on protected routes; 18/18 checks)'}
DEFERRED = {'TC-PAY-ADMIN-01': 'WP-08B (payment alert/disposition history) DEFERRED to BATCH-05; not implemented, not counted as PASS'}
PARTIAL_AC = {'AC-PAY-09-01': 'Provider-independent MOCK COMPLETED/FAILED lookup and FREE/MOCK controller read are verified (WP-08A); the AC also names VNPAY records (not exercised live) and the TC-PAY-ADMIN-01 alert/disposition obligation (WP-08B) is DEFERRED to BATCH-05'}

today = datetime.date.today().isoformat()
tcs = list(csv.DictReader(open(os.path.join(ROOT, 'docs/qa/batch-02/test-cases.csv'), encoding='utf-8-sig')))
trace = [r for r in csv.DictReader(open(os.path.join(ROOT, 'docs/ba/requirements-traceability.csv'), encoding='utf-8-sig')) if r['requirement'].startswith('FR-IDN') or r['requirement'] == 'FR-PAY-09']
canon_ac = {t['acceptance'] for t in trace}
errors = []
assert len(tcs) == len({t['test_case_id'] for t in tcs}), 'duplicate TC ids'
for tc in tcs:
    if tc['acceptance_criterion_id'] not in canon_ac: errors.append(f"{tc['test_case_id']}: AC {tc['acceptance_criterion_id']} not in canonical traceability")
unknown = set(M) - {t['test_case_id'] for t in tcs}
if unknown: errors.append(f'mapping for unknown TC ids: {sorted(unknown)}')

rows = []; used_tests = collections.defaultdict(set)
for tc in tcs:
    i = tc['test_case_id']; ac = tc['acceptance_criterion_id']; mm = re.match(r'AC-(?:IDN|PAY)-(\d\d)-(\d\d)', ac); key = (mm[1], mm[2])
    ev, basis, status, reason = [], set(), 'NOT_RUN', ''
    if i in DEFERRED: status, reason = 'DEFERRED', DEFERRED[i]
    elif i not in M: reason = 'no mapped execution evidence'
    else:
        bad = []
        for code, sub, note in M[i]:
            if code == 'U':
                c = sure.get(sub)
                if c and c[0] > 0 and c[1] == 0: ev.append(f'maven:{c[2]}:{sub}({c[0]} tests)'); basis.add('UNIT/MVC')
                else: bad.append(f'maven:{sub}')
            elif code == 'M':
                if os.path.exists(os.path.join(HERE, sub)): ev.append(MANUAL[sub]); basis.add('MANUAL_LIVE_SCRIPT')
                else: bad.append(sub)
            else:
                hits = [(k, v) for k, v in tests.items() if k[0] == SHORT[code] and sub in k[1]]
                if not hits or any(v[0] != 'passed' for _, v in hits): bad.append(f'{code}:{sub}'); continue
                if not (i in sub or key in ids(sub) or any(i in k[1] or key in ids(k[1]) for k, _ in hits)) and not note:
                    bad.append(f'unjustified:{code}:{sub}'); continue
                ev.append(f'{SHORT[code]}::{sub}' + (f' [{note}]' if note else '')); basis.add('LIVE_WEB_API_DB' if code != 'PG' else 'LIVE_ISOLATED_POSTGRESQL')
                used_tests[(SHORT[code], hits[0][0][1])].add(i)
                for k, _ in hits: used_tests[k].add(i)
        status = 'PASS' if not bad else 'FAIL'
        if bad: reason = 'mapped evidence missing/failed/unjustified: ' + ', '.join(bad)
    rows.append(dict(tc_id=i, ac_id=ac, fr_id=tc['requirement_id'], title=tc['title'], priority=tc['priority'], level=tc['test_level'], layers=tc['platform'].replace(';', '+'),
                     mobile_layer='DEFERRED (CR-SCOPE-001)' if 'MOBILE' in tc['platform'] else 'n/a', status=status, evidence_basis='+'.join(sorted(basis)),
                     executed=today if status in ('PASS', 'FAIL') else '', environment='local: Identity 8087, Ticketing 8091, Web 5173, PostgreSQL, Kafka, MOCK payments, mail sink 127.0.0.1:2525 (isolated DB for PostgreSQL fault/concurrency cases)',
                     evidence=' ; '.join(ev), reason=reason))
def write(name, data):
    with open(os.path.join(HERE, name), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, list(data[0].keys())); w.writeheader(); w.writerows(data)
write('tc-execution-matrix.csv', rows)

by_ac = collections.defaultdict(list)
for r in rows: by_ac[r['ac_id']].append(r)
acrows = []
for t in trace:
    a = t['acceptance']; rs = by_ac.get(a, []); st = {r['status'] for r in rs}
    if not rs: s = 'NOT_RUN'
    elif 'FAIL' in st: s = 'FAIL'
    elif st == {'PASS'} and a not in PARTIAL_AC: s = 'PASS'
    elif st <= {'DEFERRED'}: s = 'DEFERRED'
    elif 'PASS' in st: s = 'PARTIAL'
    else: s = 'NOT_RUN'
    if a in PARTIAL_AC and s == 'PASS': s = 'PARTIAL'
    acrows.append(dict(fr_id=t['requirement'], ac_id=a, canonical_planned_tc=t['planned_test'], detailed_tcs=';'.join(r['tc_id'] for r in rs), tc_pass=sum(r['status'] == 'PASS' for r in rs),
                       tc_deferred=sum(r['status'] == 'DEFERRED' for r in rs), tc_total=len(rs), web_first_status=s, partial_reason=PARTIAL_AC.get(a, ''),
                       mobile_layer='DEFERRED (CR-SCOPE-001)' if 'MOBILE' in t['layers'] else 'n/a'))
write('ac-execution-matrix.csv', acrows)

frrows = []
for fr in sorted({a['fr_id'] for a in acrows}):
    a = [x for x in acrows if x['fr_id'] == fr]; c = collections.Counter(x['web_first_status'] for x in a)
    frrows.append(dict(fr_id=fr, ac_total=len(a), ac_pass=c['PASS'], ac_partial=c['PARTIAL'], ac_deferred=c['DEFERRED'], ac_fail=c['FAIL'], ac_not_run=c['NOT_RUN'],
                       tc_total=sum(x['tc_total'] for x in a), tc_pass=sum(x['tc_pass'] for x in a), tc_deferred=sum(x['tc_deferred'] for x in a),
                       web_first_status='PASS' if c['PASS'] == len(a) else ('FAIL' if c['FAIL'] else 'PARTIAL')))
write('fr-execution-summary.csv', frrows)

rev = []
for (f, title), (st, rep) in sorted(tests.items()):
    tcl = sorted(used_tests.get((f, title), set()))
    rev.append(dict(spec=f, test=title, result=st, report=rep, mapped_tcs=';'.join(tcl), role='BA_TC_EVIDENCE' if tcl else 'SUPPLEMENTARY (not a BA TC: defect regression / UX / responsive / gate)'))
write('reverse-traceability.csv', rev)

cnt = collections.Counter(r['status'] for r in rows); acnt = collections.Counter(a['web_first_status'] for a in acrows)
if errors or cnt['FAIL']: print('ERRORS', errors, [r['tc_id'] for r in rows if r['status'] == 'FAIL'])
assert len(trace) == 60 and len(rows) == 77 and len({a['fr_id'] for a in acrows}) == 13, 'canonical inventory mismatch'
summary = dict(generated=today, fr=13, ac=len(trace), tc=len(rows), tc_status=dict(cnt), ac_status=dict(acnt),
               playwright_tests_unique=len(tests), playwright_status=dict(collections.Counter(v[0] for v in tests.values())),
               playwright_reports={r: hashlib.sha256(open(os.path.join(HERE, r), 'rb').read()).hexdigest() for r in REPORTS},
               maven_classes_evidenced=sorted(c for c in sure if any(code == 'U' and sub == c for v in M.values() for code, sub, _ in v)),
               maven_totals=dict(maven_total), maven_failures=dict(maven_failed),
               tests_without_ba_tc=sum(1 for r in rev if not r['mapped_tcs']), errors=errors)
json.dump(summary, open(os.path.join(HERE, 'execution-summary.json'), 'w', encoding='utf-8'), indent=2)
print(json.dumps(summary, indent=2))
print('non-PASS TC:', [(r['tc_id'], r['status']) for r in rows if r['status'] != 'PASS']); print('non-PASS AC:', [(a['ac_id'], a['web_first_status']) for a in acrows if a['web_first_status'] != 'PASS'])
