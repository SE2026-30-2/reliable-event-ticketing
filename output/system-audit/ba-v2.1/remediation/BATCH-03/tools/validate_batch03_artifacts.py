#!/usr/bin/env python3
"""Validate BATCH-03 design/QA artifacts (read-only; writes only the report given by --report).

Usage: python validate_batch03_artifacts.py [--repo <root>] [--report <file>]
Exit code 0 = all checks passed, 1 = at least one check failed.
"""
import argparse, csv, hashlib, json, os, re, sys
from collections import Counter

EXPECTED_HASH = '19f3ad2a90a410e93a017c5a9b1d27df50119d44ac776da35e530f23b6a5e401'
FRS = ['FR-EVT-%02d' % i for i in range(1, 10)] + ['FR-TYP-01']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=os.path.abspath(os.path.join(os.path.dirname(__file__), *['..'] * 6)))
    ap.add_argument('--report')
    a = ap.parse_args()
    R = a.repo
    checks = []

    def check(name, ok, detail=''):
        checks.append(dict(check=name, result='PASS' if ok else 'FAIL', detail=detail))

    def jl(*p):
        return json.load(open(os.path.join(R, *p), encoding='utf-8'))

    # --- canonical BA
    raw = open(os.path.join(R, 'docs', 'ba', 'requirements.json'), 'rb').read()
    check('canonical requirements sha256', hashlib.sha256(raw).hexdigest() == EXPECTED_HASH)
    req = json.loads(raw.decode('utf-8'))
    rq = {r['requirement_id']: r for r in req['requirements']}
    check('10 in-scope FR exist', all(f in rq for f in FRS))
    acs = [(f, x) for f in FRS if f in rq for x in rq[f]['acceptance_ids']]
    acset = {x for _, x in acs}
    check('30 in-scope AC', len(acs) == 30 and len(acset) == 30, str(len(acs)))
    check('FR-TYP-02 and FR-EVT-10 excluded from scope', 'FR-TYP-02' not in FRS and 'FR-EVT-10' not in FRS)

    qa = os.path.join('docs', 'qa', 'batch-03')
    dd = os.path.join('docs', 'design', 'batch-03')
    tcj = jl(qa, 'test-cases.json')
    tcs = tcj['test_cases']
    ids = [t['test_case_id'] for t in tcs]
    check('TC ids unique', len(ids) == len(set(ids)), '%d cases' % len(ids))
    check('TC totals match header', tcj['totals']['test_cases'] == len(tcs))
    bad = [t['test_case_id'] for t in tcs if any(x not in acset for x in t['acceptance_criterion_ids'])]
    check('TC acceptance references exist', not bad, str(bad))
    covered = {x for t in tcs for x in t['acceptance_criterion_ids']}
    check('all 30 AC covered by >=1 TC', covered >= acset, str(sorted(acset - covered)))
    prim = {t['test_case_id'] for t in tcs if t['primary']}
    check('one primary TC per AC', prim == {x.replace('AC-', 'TC-') for x in acset}, str(len(prim)))
    check('every TC has AC or finding', all(t['acceptance_criterion_ids'] or t['finding_ids'] for t in tcs))
    check('every TC NOT_RUN with no evidence', all(t['execution_status'] == 'NOT_RUN' and not t['evidence'] for t in tcs))
    check('Mobile is DEFERRED, not N/A, and not an execution platform',
          all(t['mobile'].startswith('DEFERRED') and 'MOBILE' not in t['platform'] for t in tcs))
    cnt = Counter(t['group'] for t in tcs)
    fr_n = sum(1 for t in tcs if t['requirement_id'] != 'CROSS')
    check('FR cases 78 / cross-cutting 70 / total 148', fr_n == 78 and len(tcs) - fr_n == 70 and len(tcs) == 148,
          json.dumps(dict(cnt), sort_keys=True))

    # csv agreement
    with open(os.path.join(R, qa, 'test-cases.csv'), encoding='utf-8-sig', newline='') as fh:
        csv_ids = [r['test_case_id'] for r in csv.DictReader(fh)]
    check('test-cases.csv matches test-cases.json', csv_ids == ids)

    # --- findings
    fj = jl('output', 'system-audit', 'ba-v2.1', 'batches', 'BATCH-03', 'findings.json')['findings']
    fids = [f['finding_id'] for f in fj]
    check('finding ids unique and F03-01..F03-30', len(fids) == len(set(fids)) == 30 and fids == ['F03-%02d' % i for i in range(1, 31)])
    allowed = {'UNCHANGED', 'RESOLVED_BY_BATCH02', 'REVISED', 'NEW_DEPENDENCY', 'REQUIRES_RUNTIME_VERIFICATION'}
    check('finding baseline dispositions valid', all(f['baseline_disposition'] in allowed for f in fj))
    check('finding AC references exist', all(x in acset for f in fj for x in f['acceptance_criterion_ids']))
    fset = set(fids)
    check('TC finding references exist', all(x in fset for t in tcs for x in t['finding_ids']))

    # --- tasks
    tj = jl(dd, 'implementation-tasks.json')
    tasks = tj['tasks']
    tids = [t['task_id'] for t in tasks]
    tset = set(tids)
    check('task ids unique', len(tids) == len(tset), '%d tasks' % len(tids))
    check('task dependencies exist', all(d in tset for t in tasks for d in t['depends_on']))
    # acyclic
    deps = {t['task_id']: t['depends_on'] for t in tasks}
    state = {}

    def dfs(n):
        if state.get(n) == 1:
            return False
        if state.get(n) == 2:
            return True
        state[n] = 1
        ok = all(dfs(d) for d in deps[n])
        state[n] = 2
        return ok
    check('task graph acyclic', all(dfs(n) for n in deps))
    check('task references (AC/TC/finding) exist',
          all(x in acset for t in tasks for x in t['acceptance_criteria_ids'])
          and all(x in set(ids) for t in tasks for x in t['planned_test_ids'])
          and all(x in fset for t in tasks for x in t['finding_ids']))
    wpd = tj['work_package_dependencies']
    wp_of = {t['task_id']: t['work_package'] for t in tasks}
    incons = [(t['task_id'], d) for t in tasks for d in t['depends_on']
              if wp_of[d] != t['work_package'] and wp_of[d] not in wpd[t['work_package']]]
    # transitive allowance
    def closure(w, seen=None):
        seen = seen or set()
        for x in wpd.get(w, []):
            if x not in seen:
                seen.add(x)
                closure(x, seen)
        return seen
    incons = [(a1, d) for a1, d in incons if wp_of[d] not in closure(wp_of[a1])]
    check('task dependencies consistent with work-package dependencies', not incons, str(incons))
    check('work packages WP03-00..09 present', set(wpd) == {'WP03-%02d' % i for i in range(10)})
    check('no implementation task beyond WP03-00 started',
          all(t['status'] in ('NOT_STARTED', 'PENDING_TL') for t in tasks if t['work_package'] != 'WP03-00'))
    ac_tasks = {x for t in tasks for x in t['acceptance_criteria_ids']}
    check('all 30 AC mapped to >=1 task', ac_tasks >= acset, str(sorted(acset - ac_tasks)))

    # --- traceability csv (forward and reverse)
    with open(os.path.join(R, qa, 'requirements-test-traceability.csv'), encoding='utf-8-sig', newline='') as fh:
        rows = list(csv.DictReader(fh))
    check('traceability has 30 AC rows', len(rows) == 30 and {r['acceptance_criterion_id'] for r in rows} == acset)
    fwd_ok = all(all(x in set(ids) for x in r['detailed_test_case_ids'].split(';') if x) and r['detailed_test_case_ids'] for r in rows)
    check('forward traceability (AC -> TC exist)', fwd_ok)
    by_ac = {r['acceptance_criterion_id']: set(r['detailed_test_case_ids'].split(';')) for r in rows}
    rev_ok = all(t['test_case_id'] in by_ac[x] for t in tcs for x in t['acceptance_criterion_ids'])
    check('reverse traceability (TC -> AC row)', rev_ok)
    task_in_rows = {x for r in rows for x in r['implementation_task_ids'].split(';') if x}
    check('traceability task ids exist', task_in_rows <= tset)

    # --- cross batch obligations
    ob = jl(dd, 'cross-batch-obligations.json')['obligations']
    check('cross-batch obligations have owners', all(o['owner'] for o in ob) and len({o['id'] for o in ob}) == len(ob), '%d' % len(ob))


    # --- Standard Dataset v2.0 roster (design only; nothing seeded)
    import datetime as _dt, re as _re
    ro = jl(dd, 'standard-dataset-v2', 'ticketing-roster.json')
    evs = ro['events']; pres = ro['preserved' + 'Events']
    idr = jl('backend', 'identity-service', 'scripts', 'standard-dataset-roster.json')
    good_org = {x['email'] for x in idr if 'ORGANIZER' in x['roles'] and x['status'] == 'ACTIVE' and x['emailVerified']}
    check('roster: 57 new + 3 preserved = 60 events', len(evs) == 57 and len(pres) == 3)
    corr = {p['preservedKey']: (p['proposedCategoryCorrection'] or p['category']) for p in pres}
    cats = Counter([e['category'] for e in evs] + list(corr.values()))
    check('roster: category distribution 15/10/12/8/10/5', dict(cats) == dict(MUSIC=15, SPORTS=10, SEMINAR=12, ARTS=8, COMMUNITY=10, OTHER=5), str(dict(cats)))
    lcs = Counter([e['lifecycle'] for e in evs] + [p['lifecycle'] for p in pres])
    check('roster: lifecycle 30 eligible / 12 draft / 12 ended / 6 cancelled', dict(lcs) == {'PUBLISHED_ELIGIBLE': 30, 'DRAFT': 12, 'ENDED': 12, 'CANCELLED': 6}, str(dict(lcs)))
    ntypes = sum(len(e['ticketTypes']) for e in evs) + sum(p['existingTicketTypes'] + len(p['proposedAdditions']) for p in pres)
    check('roster: 180 ticket types (new + preserved + proposed additions)', ntypes == 180, str(ntypes))
    names = [e['name'] for e in evs]
    check('roster: event names unique and not placeholders', len(names) == len(set(names)) and not any(_re.search(r'(?i)\b(test|demo|event)\s*\d+', n) for n in names))
    check('roster: seed keys unique', len({e['seedKey'] for e in evs}) == 57 and len({t['seedKey'] for e in evs for t in e['ticketTypes']}) == 171)
    check('roster: owners are ACTIVE verified ORGANIZER accounts in the BATCH-02 roster', {e['organizerEmail'] for e in evs} <= good_org)
    anchor = _dt.datetime.fromisoformat(ro['anchorDate'] + 'T00:00:00+07:00')
    P = _dt.datetime.fromisoformat
    ok = True; why = []
    for e in evs:
        s0, e0 = P(e['startsAt']), P(e['endsAt'])
        if not e0 > s0: ok = False; why.append(e['seedKey'] + ' window')
        if len(e['name']) > 160 or len(e['venue']) > 200 or len(e['description']) > 4000: ok = False; why.append(e['seedKey'] + ' length')
        if e['lifecycle'] == 'ENDED' and not e0 < anchor: ok = False; why.append(e['seedKey'] + ' not ended')
        if e['lifecycle'] != 'ENDED' and not s0 > anchor: ok = False; why.append(e['seedKey'] + ' not future')
        if (e['salesStartAt'] is None) != (e['salesEndAt'] is None): ok = False; why.append(e['seedKey'] + ' sales one-sided')
        if e['salesStartAt'] and not (P(e['salesStartAt']) < P(e['salesEndAt']) <= e0): ok = False; why.append(e['seedKey'] + ' sales window')
        if e['lifecycle'] == 'CANCELLED' and not (1 <= len((e['cancelReason'] or '').strip()) <= 500): ok = False; why.append(e['seedKey'] + ' reason')
        if (e['createMode'] == 'SQL_HISTORICAL') != (e['lifecycle'] == 'ENDED'): ok = False; why.append(e['seedKey'] + ' mode')
        for t in e['ticketTypes']:
            if t['priceCents'] != t['priceVnd'] * 100 or t['priceVnd'] < 0: ok = False; why.append(t['seedKey'] + ' price')
            if not (1 <= t['maxEntries'] <= 50 and 1 <= t['bundleSize'] <= 20 and t['quota'] >= t['bundleSize'] and t['quota'] >= 1): ok = False; why.append(t['seedKey'] + ' limits')
            if not (P(t['validFrom']) < P(t['validUntil'])) or len(t['name']) > 120: ok = False; why.append(t['seedKey'] + ' window/name')
    check('roster: dates, sales windows, limits, prices (integer cents = VND x 100) valid', ok, str(why[:6]))
    check('roster: no financial/ticket history fabricated (no tickets or payments in roster)', not any(k in json.dumps(ro) for k in ('"payments"', '"tickets"', 'COMPLETED', 'REFUNDED')))

    # --- docs present
    need = ['README.md', 'implementation-tasks.json']
    miss = [n for n in need if not os.path.exists(os.path.join(R, dd, n))]
    check('design README and tasks present', not miss, str(miss))

    failed = [c for c in checks if c['result'] == 'FAIL']
    report = dict(validator='validate_batch03_artifacts.py', baseline_revision=tj.get('baseline_revision'),
                  total=len(checks), passed=len(checks) - len(failed), failed=len(failed), checks=checks,
                  note='Artifact (design/traceability) validation only. No BATCH-03 test case has been executed; all remain NOT_RUN.')
    if a.report:
        os.makedirs(os.path.dirname(a.report), exist_ok=True)
        json.dump(report, open(a.report, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for c in checks:
        print('%-5s %s %s' % (c['result'], c['check'], ('- ' + c['detail']) if c['detail'] and c['result'] == 'FAIL' else ''))
    print('%d/%d checks passed' % (report['passed'], report['total']))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
