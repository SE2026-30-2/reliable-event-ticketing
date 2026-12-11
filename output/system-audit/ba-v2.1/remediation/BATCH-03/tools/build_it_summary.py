#!/usr/bin/env python3
"""Regenerates evidence/backend-test-summary.json (ticketing block) and evidence/canonical-api-it-summary.json from the JUnit XML
reports of the last `mvnw verify -Pintegration-tests` run (target/surefire-reports = unit, target/failsafe-reports = integration).
The identity block is carried over unchanged (Identity source was not modified)."""
import glob, json, os, sys, xml.etree.ElementTree as ET
R = os.path.abspath(os.path.join(os.path.dirname(__file__), *['..'] * 6))
T = os.path.join(R, 'backend/ticketing-platform/target')
EV = os.path.join(R, 'output/system-audit/ba-v2.1/remediation/BATCH-03/evidence')
def read(dirname, kind):
    suites = []
    for f in sorted(glob.glob(os.path.join(T, dirname, 'TEST-*.xml'))):
        s = ET.parse(f).getroot()
        cases = [c for c in s.iter('testcase')]
        suites.append(dict(suite=s.get('name'), kind=kind, tests=int(s.get('tests')), failures=int(s.get('failures')), errors=int(s.get('errors')),
                           skipped=int(s.get('skipped')), methods=[c.get('name') for c in cases],
                           cases=[dict(method=c.get('name'), status='FAIL' if (c.find('failure') is not None or c.find('error') is not None) else 'SKIP' if c.find('skipped') is not None else 'PASS') for c in cases]))
    return suites
unit, it = read('surefire-reports', 'unit'), read('failsafe-reports', 'integration')
tot = lambda xs, k: sum(x[k] for x in xs)
old = json.load(open(os.path.join(EV, 'backend-test-summary.json'), encoding='utf-8-sig'))
out = dict(executedAt=sys.argv[1] if len(sys.argv) > 1 else 'final working tree', command=old['command'],
           ticketing=dict(totals=dict(tests=tot(unit, 'tests') + tot(it, 'tests'), failures=tot(unit, 'failures') + tot(it, 'failures'),
                                      errors=tot(unit, 'errors') + tot(it, 'errors'), skipped=tot(unit, 'skipped') + tot(it, 'skipped'),
                                      unit=tot(unit, 'tests'), integration=tot(it, 'tests')),
                          suites=[{k: v for k, v in x.items() if k != 'cases'} for x in unit + it]))
for k, v in old.items():
    if k not in out: out[k] = v
json.dump(out, open(os.path.join(EV, 'backend-test-summary.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
canon = [x for x in it if x['suite'].startswith('com.ticketing.Canonical')]
cases = [dict(**{'class': x['suite'].split('.')[-1]}, **c) for x in canon for c in x['cases']]
old_c = json.load(open(os.path.join(EV, 'canonical-api-it-summary.json'), encoding='utf-8-sig'))
json.dump(dict(classes=len(canon), environment=old_c['environment'] + '; CanonicalLateIpnIT additionally uses a real Kafka broker and a real HTTP server (provider IPN signed with the production HMAC scheme)',
               executedOn=out['executedAt'], tests=len(cases), passed=sum(c['status'] == 'PASS' for c in cases), cases=cases),
          open(os.path.join(EV, 'canonical-api-it-summary.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(out['ticketing']['totals'], 'canonical', len(canon), 'classes', len(cases), 'cases')
