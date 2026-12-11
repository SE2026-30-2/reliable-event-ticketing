#!/usr/bin/env python3
"""Builds docs/qa/batch-03/fr-matrix.csv, ac-matrix.csv and acceptance-matrix.md from the traceability design table and the
executed TC results. Rules: AC = PASS only if every TC mapped to it is PASS; if any TC is DEFERRED/PARTIAL the AC is PARTIAL
(or DEFERRED when every non-PASS TC is an approved deferral); FR-EVT-10 is cross-batch and is never reported PASS."""
import csv, os
from collections import OrderedDict, Counter
R = os.path.abspath(os.path.join(os.path.dirname(__file__), *['..'] * 6))
Q = os.path.join(R, 'docs/qa/batch-03')
res = {r['test_case_id']: r['execution_status'] for r in csv.DictReader(open(os.path.join(Q, 'test-execution-results.csv'), encoding='utf-8-sig'))}
trace = list(csv.DictReader(open(os.path.join(Q, 'requirements-test-traceability.csv'), encoding='utf-8-sig')))
def roll(statuses):
    c = Counter(statuses)
    if not statuses: return 'NOT_RUN'
    if set(c) == {'PASS'}: return 'PASS'
    if c.get('FAIL'): return 'FAIL'
    if c.get('BLOCKED'): return 'BLOCKED'
    nonpass = {k for k in c if k != 'PASS'}
    if nonpass == {'DEFERRED'}: return 'DEFERRED' if c.get('PASS', 0) == 0 else 'PARTIAL'
    if nonpass == {'NOT_RUN'}: return 'NOT_RUN' if c.get('PASS', 0) == 0 else 'PARTIAL'
    return 'PARTIAL'
ac_rows, by_fr = [], OrderedDict()
for t in trace:
    tcs = [x for x in t['detailed_test_case_ids'].split(';') if x]
    st = [res.get(x, 'NOT_RUN') for x in tcs]
    status = roll(st)
    ac_rows.append(dict(requirement_id=t['requirement_id'], acceptance_criterion_id=t['acceptance_criterion_id'], tc_count=len(tcs),
                        status=status, pass_count=st.count('PASS'), non_pass=';'.join(f'{x}={s}' for x, s in zip(tcs, st) if s != 'PASS'),
                        tcs=';'.join(tcs)))
    by_fr.setdefault(t['requirement_id'], []).extend(tcs)
fr_rows = []
for fr, tcs in by_fr.items():
    tcs = list(dict.fromkeys(tcs)); st = [res.get(x, 'NOT_RUN') for x in tcs]
    status = roll(st)
    note = ''
    if fr == 'FR-EVT-10':
        status = 'CROSS_BATCH' if status in ('PASS', 'PARTIAL') else status
        note = 'Cross-batch requirement: BATCH-03 provides the admission/lock protocol and RB-1 minimum protection; never PASS in BATCH-03 (obligations XB-01..XB-15).'
    fr_rows.append(dict(requirement_id=fr, tc_count=len(tcs), status=status, pass_count=st.count('PASS'),
                        non_pass=';'.join(f'{x}={s}' for x, s in zip(tcs, st) if s != 'PASS'), note=note))
for name, rows in (('ac-matrix.csv', ac_rows), ('fr-matrix.csv', fr_rows)):
    with open(os.path.join(Q, name), 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
cf, ca, ct = Counter(r['status'] for r in fr_rows), Counter(r['status'] for r in ac_rows), Counter(res.values())
md = ['# BATCH-03 — FR / AC / TC acceptance matrices (derived from executed results)', '',
      f'TC results ({len(res)}): ' + ', '.join(f'{k} {v}' for k, v in sorted(ct.items())), '',
      f'AC ({len(ac_rows)}): ' + ', '.join(f'{k} {v}' for k, v in sorted(ca.items())), '',
      f'FR ({len(fr_rows)}): ' + ', '.join(f'{k} {v}' for k, v in sorted(cf.items())), '',
      '## FR', '', '| FR | TC | Status | Non-PASS TCs / note |', '|---|---|---|---|'] + \
     [f"| {r['requirement_id']} | {r['tc_count']} | {r['status']} | {r['non_pass'] or '-'} {r['note']} |" for r in fr_rows] + \
     ['', 'FR-EVT-10 (cross-batch with BATCH-04/05/06/07) is not part of this traceability table and is **never PASS in BATCH-03**; BATCH-03 provides the admission/lock protocol and the RB-1 minimum protection (obligations XB-01..XB-19 in docs/design/batch-03/cross-batch-obligations.json).', '', '## AC', '', '| AC | TC | Status | Non-PASS TCs |', '|---|---|---|---|'] + \
     [f"| {r['acceptance_criterion_id']} | {r['tc_count']} | {r['status']} | {r['non_pass'] or '-'} |" for r in ac_rows]
open(os.path.join(Q, 'acceptance-matrix.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')
print('TC', dict(ct), 'AC', dict(ca), 'FR', dict(cf))
