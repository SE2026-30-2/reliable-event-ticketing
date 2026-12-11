#!/usr/bin/env python3
"""Validate BATCH-04 design/QA/evidence artifacts (read-only; writes only the report given by --report).

Usage: python validate_batch04_artifacts.py [--repo <root>] [--report <file>]
Exit code 0 = every check passed, 1 = at least one failed. No count is hard-coded except the canonical scope (6 FR / 29 AC) and the 27 finding ids;
the number of test cases is whatever the inventory holds (the original 251 is explained in qa-baseline-reconciliation.md, not enforced here).
"""
import argparse, csv, hashlib, json, os, re, sys
from collections import Counter

EXPECTED_HASH_PREFIX = '19f3ad2a'
FRS = ['FR-RES-01', 'FR-RES-02', 'FR-RES-03', 'FR-RES-04', 'FR-RES-05', 'FR-TYP-02']
STATUSES = {'PASS', 'FAIL', 'PARTIAL', 'BLOCKED', 'NOT_RUN', 'DEFERRED', 'SUPERSEDED'}
DISPOSITIONS = {'RESOLVED_VERIFIED', 'RESOLVED_WITH_LIMITATION', 'PARTIAL', 'DEFERRED', 'NOT_REPRODUCED'}
FINDINGS = ['F04-%02d' % i for i in range(1, 28)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=os.path.abspath(os.path.join(os.path.dirname(__file__), *['..'] * 6)))
    ap.add_argument('--report')
    a = ap.parse_args()
    R = a.repo
    checks = []

    def check(name, ok, detail=''):
        checks.append(dict(check=name, result='PASS' if ok else 'FAIL', detail=str(detail)[:600]))

    def P(*p):
        return os.path.join(R, *p)

    def jl(*p):
        return json.load(open(P(*p), encoding='utf-8-sig'))

    def rows(*p):
        return list(csv.DictReader(open(P(*p), encoding='utf-8-sig', newline='')))

    qa = ['docs', 'qa', 'batch-04']
    ev = ['output', 'system-audit', 'ba-v2.1', 'remediation', 'BATCH-04', 'evidence']
    # ---- canonical scope
    raw = open(P('docs', 'ba', 'requirements.json'), 'rb').read()
    check('canonical requirements hash prefix', hashlib.sha256(raw).hexdigest().startswith(EXPECTED_HASH_PREFIX))
    rq = {r['requirement_id']: r for r in json.loads(raw.decode('utf-8'))['requirements']}
    check('6 canonical FR exist', all(f in rq for f in FRS))
    acset = {x for f in FRS if f in rq for x in rq[f]['acceptance_ids']}
    check('29 canonical AC', len(acset) == 29, len(acset))

    # ---- test cases
    tcj = jl(*qa, 'test-cases.json')
    tcs = tcj['testCases']
    ids = [t['test_case_id'] for t in tcs]
    check('TC ids unique', len(ids) == len(set(ids)), '%d cases' % len(ids))
    canon = [t for t in tcs if t['origin'] == 'CANONICAL_BA']
    check('29 canonical BA TCs, one per AC', len(canon) == 29 and {t['acceptance_criterion_ids'][0] for t in canon} == acset, len(canon))
    check('every TC has requirement + origin + provenance', all(t['requirement_id'] and t['origin'] in ('CANONICAL_BA', 'DESIGN_RECOVERED', 'SUPPLEMENTARY') and t['provenance'] for t in tcs))
    bad = [t['test_case_id'] for t in tcs if any(x not in acset for x in t['acceptance_criterion_ids'])]
    check('TC acceptance references exist', not bad, bad)
    covered = {x for t in tcs for x in t['acceptance_criterion_ids']}
    check('every AC covered by >=1 TC', covered >= acset, sorted(acset - covered))
    check('status values valid', all(t['execution_status'] in STATUSES for t in tcs), Counter(t['execution_status'] for t in tcs))
    check('PASS only with automated evidence (or a named repository/manual verification)', all(t['evidence_ref'] and (t['automation_ref'] or t['evidence_ref'].startswith(('check:', 'manual:'))) for t in tcs if t['execution_status'] == 'PASS'))
    check('non-PASS cases carry rationale and owner', all(t['deferral_rationale'] and t['owner'] for t in tcs if t['execution_status'] in ('NOT_RUN', 'DEFERRED', 'PARTIAL', 'SUPERSEDED')))
    check('every TC has preconditions/steps, expected and actual text', all(t['preconditions_and_steps'] and t['expected'] and t['actual'] for t in tcs))
    sup = [t for t in tcs if t['origin'] == 'SUPPLEMENTARY']
    check('supplementary cases flagged as group-recovered', all('NOT preserved' in t['provenance'] for t in sup), len(sup))
    check('expectation deltas recorded for changed expectations', all(t['expectation_delta'] for t in tcs if t['test_case_id'] in ('R01-14', 'R03-09', 'R05-11', 'DET-08')))
    csv_ids = [r['test_case_id'] for r in rows(*qa, 'test-cases.csv')]
    check('test-cases.csv matches test-cases.json', csv_ids == ids)
    res = rows(*qa, 'test-execution-results.csv')
    check('execution results match test cases (id, status)', [(r['test_case_id'], r['execution_status']) for r in res] == [(t['test_case_id'], t['execution_status']) for t in tcs])
    tr = rows(*qa, 'requirements-test-traceability.csv')
    check('traceability has 29 AC rows', len(tr) == 29 and {r['acceptance_criterion_id'] for r in tr} == acset)
    all_ids = set(ids)
    check('traceability TC references exist', all(x in all_ids for r in tr for x in (r['canonical_tc_id'] + ';' + r['detailed_test_case_ids']).split(';') if x))
    check('AC matrix has 29 rows; FR matrix 6 rows', len(rows(*qa, 'ac-matrix.csv')) == 29 and len(rows(*qa, 'fr-matrix.csv')) == 6)
    acm = rows(*qa, 'ac-matrix.csv'); frm = rows(*qa, 'fr-matrix.csv')
    by_id = {t['test_case_id']: t for t in tcs}
    bad_ac = []
    for r in acm:
        gate = [t for t in tcs if r['acceptance_criterion_id'] in t['acceptance_criterion_ids'] and t['origin'] != 'SUPPLEMENTARY']
        sts = [t['execution_status'] for t in gate]
        if r['ac_status'] == 'PASS' and any(x not in ('PASS', 'SUPERSEDED') for x in sts):
            bad_ac.append(r['acceptance_criterion_id'])
        if r['ac_status'] == 'PASS_WITH_DEFERRED_ASSERTION' and not any(x == 'DEFERRED' for x in sts):
            bad_ac.append(r['acceptance_criterion_id'])
    check('no AC is PASS merely because its canonical TC passed (every mandatory mapped case is PASS/SUPERSEDED)', not bad_ac, bad_ac)
    bad_fr = [r['requirement_id'] for r in frm if r['fr_status'] == 'PASS' and (int(r['mandatory_other']) or int(r['acs_partial_or_fail']) or int(r['acs_pass_with_deferred']))]
    check('no FR is PASS while an AC or mandatory case is not', not bad_fr, bad_fr)
    check('overlap relation recorded for canonical and design cases', all('overlaps' in t for t in tcs) and any(t['overlaps'] for t in tcs if t['origin'] == 'CANONICAL_BA'))
    bl = rows(*qa, 'test-automation-backlog.csv')
    backlog_ids = {x for r in bl for x in r['planned_case_ids'].split(';') if x}
    open_ids = {t['test_case_id'] for t in tcs if t['execution_status'] in ('NOT_RUN', 'DEFERRED', 'PARTIAL')}
    check('every open case is in the automation backlog', open_ids <= backlog_ids, sorted(open_ids - backlog_ids)[:10])

    # ---- evidence refs resolve against the recorded run index
    idx = jl(*ev, 'test-run-index.json')
    junit, pw = idx['junit'], idx['playwright']
    miss = []
    for t in tcs:
        for sel in filter(None, t['automation_ref'].split(';')):
            if sel.startswith('pw:'):
                spec, _, title = sel[3:].partition('#')
                if not any(title in k for k in pw.get(spec, {})):
                    miss.append(sel)
            else:
                cls, _, pre = sel.partition('#')
                if not any(m.startswith(pre) for m in junit.get(cls, {})):
                    miss.append(sel)
    check('every automation reference resolves in the recorded run', not miss, miss[:5])
    failing = [t['test_case_id'] for t in tcs if t['execution_status'] == 'PASS' and any(
        (sel.startswith('pw:') and any(title in k and v != 'PASS' for k, v in pw.get(sel[3:].partition('#')[0], {}).items() for title in [sel[3:].partition('#')[2]])) or
        (not sel.startswith('pw:') and any(m.startswith(sel.partition('#')[2]) and s != 'PASS' for m, s in junit.get(sel.partition('#')[0], {}).items()))
        for sel in t['automation_ref'].split(';') if sel)]
    check('no PASS case maps to a non-passing test', not failing, failing)

    # ---- findings
    fj = jl(*qa, 'findings-disposition.json')
    fids = [f['finding_id'] for f in fj]
    base = [x for x in fids if x.startswith('F04-')]
    expect = [x for x in FINDINGS if x != 'F04-06'] + ['F04-06a', 'F04-06b']
    check('F04-01..27 all present (F04-06 split into 06a/06b)', sorted(base) == sorted(expect), sorted(set(expect) ^ set(base)))
    check('finding ids unique', len(fids) == len(set(fids)))
    check('supplementary findings recorded incl. concurrent-cancel double release', any(f['finding_id'] == 'SF-01' and 'twice' in f['original_defect'] for f in fj))
    need = ['severity', 'original_defect', 'root_cause', 'current_implementation', 'source_evidence', 'runtime_verification', 'final_disposition']
    check('findings carry every required field', all(f[k] for f in fj for k in need))
    check('finding dispositions valid', all(f['final_disposition'] in DISPOSITIONS for f in fj), Counter(f['final_disposition'] for f in fj))
    check('limited/partial/deferred findings name limitations and owner', all(f['limitations'] and f['owning_batch_if_deferred'] for f in fj if f['final_disposition'] in ('PARTIAL', 'DEFERRED')))
    unresolved = []
    for f in fj:
        for sel in filter(None, (s.strip() for s in f['runtime_verification'].split(';'))):
            if sel.startswith('pw:'):
                spec, _, title = sel[3:].partition('#')
                if not any(title in k and v == 'PASS' for k, v in pw.get(spec, {}).items()):
                    unresolved.append((f['finding_id'], sel))
            elif '#' in sel and ' ' not in sel.split('#')[0]:
                cls, _, pre = sel.partition('#')
                hits = {m: s for m, s in junit.get(cls, {}).items() if m.startswith(pre)}
                if not hits or any(s != 'PASS' for s in hits.values()):
                    unresolved.append((f['finding_id'], sel))
    check('every runtime-verification test of a finding exists and passed in the recorded run', not unresolved, unresolved[:6])
    check('source evidence files exist', all(os.path.exists(P(*x.split('/'))) for f in fj for x in f['source_evidence'].split(';') if x), [x for f in fj for x in f['source_evidence'].split(';') if x and not os.path.exists(P(*x.split('/')))][:4])

    # ---- dataset
    man = jl(*ev, 'dataset', 'seed-manifest-v3.json')['entries']
    check('dataset manifest: 195 unique scenarios with reservation ids', len(man) == 195 and len({e['reservationId'] for e in man.values()}) == 195)
    rec = jl(*ev, 'dataset', 'dataset-reconciliation.json')
    check('dataset reconciliation has no problems and no unexplained reservation', not rec['problems'] and rec['classification']['unexplained'] == 0, rec['problems'][:3])
    check('dataset invariants: no oversell, no negative counter, no counter mismatch', rec['counters'] == {'oversold': 0, 'negative': 0} and not rec['counterMismatches'])
    check('dataset: 60 events / 180 original types / 120 identity users / 60 banners', (rec['batch03Baseline']['events'], rec['batch03Baseline']['ticketTypesCreatedBeforeBatch04Seeding'], rec['batch03Baseline']['identityUsers'], rec['batch03Baseline']['eventsWithBanner']) == (60, 180, 120, 60))
    check('dataset: 13 FAILED MOCK payments kept and labelled non-revenue', sum(x['n'] for x in rec['paymentByStatusProvider'] if x['status'] == 'FAILED' and x['provider'] == 'MOCK') == 13 and 'not revenue' in rec['mockNote'])
    check('dataset: manifest states match reconciliation', rec['manifestStates'] == dict(Counter(e['state'] for e in man.values())))
    idem = jl(*ev, 'dataset', 'idempotency-result.json')
    check('strict idempotency: before/after identical (ids and business values)', idem['identical'] and not idem['differences'], idem.get('differences'))

    # ---- migration / V16
    mig = P('backend', 'ticketing-platform', 'src', 'main', 'resources', 'db', 'migration')
    v16 = [f for f in os.listdir(mig) if f.startswith('V16__')]
    check('V16 migration present, no NOT VALID constraint', len(v16) == 1 and 'NOT VALID' not in re.sub(r'--[^\n]*', '', open(os.path.join(mig, v16[0]), encoding='utf-8').read()).upper())
    check('V16 preflight evidence present', os.path.exists(P(*ev, 'preflight-v16-main-readonly.txt')))
    mf = jl(*ev, 'dataset', 'migration-v16-main.json') if os.path.exists(P(*ev, 'dataset', 'migration-v16-main.json')) else None
    check('V16 applied-state evidence (flyway history + validated constraints)', bool(mf) and mf.get('flywaySuccess') is True and all(c['validated'] for c in mf['constraints']), mf and mf.get('constraints'))

    # ---- regression summary agrees with the reports
    rs = jl(*ev, 'regression-summary.json')
    check('regression summary: no failures/errors in unit or integration runs', all(rs[k]['failures'] == 0 and rs[k]['errors'] == 0 for k in ('unit', 'integration')), {k: rs[k] for k in ('unit', 'integration')})
    check('regression summary records the tested source state', rs['testedSourceState']['gitHead'] and rs['testedSourceState']['contentSha256'])
    pws = [v for v in rs['playwright'].values() if v]
    check('playwright suites recorded with no unexpected failures', bool(pws) and all(v['unexpected'] == 0 for v in pws), rs['playwright'])

    # ---- screenshots
    sm = jl(*ev, 'screenshots', 'screenshot-manifest.json')['screenshots']
    check('screenshot manifest: files exist, unique id+viewport', all(os.path.exists(P(*ev, 'screenshots', m['file'])) for m in sm) and len({(m['id'], m['viewport']) for m in sm}) == len(sm), len(sm))
    sc = {m['scenario'] for m in sm}
    wanted = ['Event details', 'bundle', 'Checkout', 'countdown', 'cancel', 'Free', 'Low inventory', 'Sold out', 'cap', 'Expired', 'Payment-protected', 'MOCK checkout', 'Issued ticket']
    check('screenshot gallery covers the required states', all(any(w.lower() in s.lower() for s in sc) for w in wanted), [w for w in wanted if not any(w.lower() in s.lower() for s in sc)])
    check('screenshots exist on desktop, tablet and mobile', {m['viewport'] for m in sm} >= {'desktop', 'tablet', 'mobile'})
    idx_html = open(P(*ev, 'screenshots', 'index.html'), encoding='utf-8').read()
    check('screenshot index lists every manifest file', all(m['file'] in idx_html for m in sm))
    check('screenshot fixtures are isolated QA data or the standard dataset', all(m.get('fixture', 'ZZ-E2E') in ('ZZ-E2E', 'Standard Dataset v3.0') for m in sm))

    # ---- docs: design/QA artifacts + obligations
    must = ['docs/qa/batch-04/qa-baseline-reconciliation.md', 'docs/qa/batch-04/findings-disposition.md', 'docs/qa/batch-04/expectation-deltas.md', 'docs/qa/batch-04/account-lock-path-verification.md',
            'docs/qa/batch-04/batch05-handoff-obligations.md', 'docs/qa/batch-04/test-execution-and-disposition.md', 'docs/qa/batch-04/route-policy-matrix.md', 'docs/qa/batch-04/osiv-mutation-path-audit.md', 'docs/qa/batch-04/xb16-xb18-assertion-mapping.md', 'docs/qa/batch-04/final-reconciliation.md', 'output/system-audit/ba-v2.1/remediation/BATCH-04/acceptance-record.md', 'output/system-audit/ba-v2.1/remediation/BATCH-04/evidence/dataset/identity-reconciliation.json',
            'backend/ticketing-platform/scripts/demo-active-holds.ps1', 'output/system-audit/ba-v2.1/remediation/BATCH-04/evidence/dialog-evidence.json', 'docs/design/batch-04/04-Transaction-and-Lock-Graph.md',
            'docs/design/batch-04/07-API-Contract.md', 'docs/design/batch-04/10-ADR-and-Decision-Register.md', 'output/system-audit/ba-v2.1/remediation/BATCH-04/implementation-checkpoint.md']
    check('required design/QA documents exist', all(os.path.exists(P(*m.split('/'))) for m in must), [m for m in must if not os.path.exists(P(*m.split('/')))])
    ob = open(P(*qa, 'batch05-handoff-obligations.md'), encoding='utf-8').read()
    check('cross-batch obligations named (XB-19 refund execution, RB-1, stuck PENDING, D-15prime)', all(k in ob for k in ('XB-19', 'RB-1', 'PENDING', 'D-15')))
    chk = open(P(*ev, '..', 'implementation-checkpoint.md'), encoding='utf-8').read()
    wps = re.findall(r'\|\s*(WP04-[0-9A-Z]+)\s*\|', chk)
    check('checkpoint lists the work packages once each', len(wps) == len(set(wps)) and len(wps) >= 9 and 'WP04-QA01' in wps, wps)
    adr = open(P('docs', 'design', 'batch-04', '10-ADR-and-Decision-Register.md'), encoding='utf-8').read()
    check('approved decisions D-09, D-12 and D-15prime recorded', all(k in adr for k in ('D-09', 'D-12', "D-15")))
    lock = open(P('docs', 'design', 'batch-04', '04-Transaction-and-Lock-Graph.md'), encoding='utf-8').read()
    check('misleading "captured funds never coexist" claim withdrawn', 'withdrawn' in lock and 'REFUND_REQUIRED' in lock)

    # ---- hygiene: no tokens/secrets in tracked evidence
    leaks = []
    for base in (P(*qa), P(*ev)):
        for dp, _, fns in os.walk(base):
            for fn in fns:
                if fn.endswith(('.json', '.csv', '.md', '.html', '.txt')):
                    t = open(os.path.join(dp, fn), encoding='utf-8', errors='ignore').read()
                    if re.search(r'eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}', t) or re.search(r'(?i)password\s*[:=]\s*["\']?[^\s"\',]{6,}', t) or 'BEGIN PRIVATE KEY' in t:
                        leaks.append(os.path.join(dp, fn)[len(R) + 1:])
    check('no JWT / password / private key text in QA or evidence files', not leaks, leaks[:4])

    summary = Counter(c['result'] for c in checks)
    out = dict(validator='validate_batch04_artifacts', summary=dict(summary), checks=checks)
    if a.report:
        json.dump(out, open(a.report, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
    for c in checks:
        print('%-4s %s%s' % (c['result'], c['check'], ('  -> ' + c['detail']) if c['result'] == 'FAIL' and c['detail'] else ''))
    print('\n%d checks: %s' % (len(checks), dict(summary)))
    sys.exit(1 if summary.get('FAIL') else 0)


if __name__ == '__main__':
    main()
