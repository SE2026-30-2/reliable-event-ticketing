#!/usr/bin/env python3
"""Summarises the last backend (surefire = unit, failsafe = integration) and Playwright runs into evidence/regression-summary.json,
with the tested source state (git HEAD + a content hash of every modified/untracked non-ignored file under backend/ and frontend/ - i.e. code and tests, not docs).
Read-only on the project; no secrets are read (it hashes file bytes only)."""
import glob, hashlib, json, subprocess, sys, xml.etree.ElementTree as ET, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
EV = ROOT / 'output/system-audit/ba-v2.1/remediation/BATCH-04/evidence'


def junit(kind):
    tot = dict(files=0, tests=0, failures=0, errors=0, skipped=0)
    per = {}
    for f in glob.glob(str(ROOT / f'backend/ticketing-platform/target/{kind}-reports/TEST-*.xml')):
        r = ET.parse(f).getroot()
        tot['files'] += 1
        for k in ('tests', 'failures', 'errors', 'skipped'):
            tot[k] += int(r.get(k, 0))
        per[r.get('name').rsplit('.', 1)[-1]] = dict(tests=int(r.get('tests', 0)), failures=int(r.get('failures', 0)), errors=int(r.get('errors', 0)), skipped=int(r.get('skipped', 0)))
    return tot, dict(sorted(per.items()))


def pw(name):
    p = ROOT / 'frontend/tmp' / name
    if not p.exists():
        return None
    s = json.loads(p.read_text(encoding='utf-8')).get('stats', {})
    return dict(expected=s.get('expected', 0), unexpected=s.get('unexpected', 0), skipped=s.get('skipped', 0), flaky=s.get('flaky', 0))


def pw_merged(base, overrides):
    """Final status per test title: the base run, overridden by later targeted reruns of the same tests (e.g. tests that hit Identity's 5/min registration limit)."""
    def walk(suite, acc):
        for sp in suite.get('specs', []):
            for t in sp.get('tests', []):
                acc[(sp.get('file', suite.get('file', '')), sp['title'])] = t.get('status')
        for c in suite.get('suites', []):
            walk(c, acc)
    final = {}
    for name in [base] + overrides:
        p = ROOT / 'frontend/tmp' / name
        if not p.exists():
            continue
        acc = {}
        for su in json.loads(p.read_text(encoding='utf-8')).get('suites', []):
            walk(su, acc)
        for k, v in acc.items():
            if name == base or v == 'expected':
                final[k] = v
    vals = list(final.values())
    return dict(expected=vals.count('expected'), unexpected=vals.count('unexpected'), skipped=vals.count('skipped'), flaky=vals.count('flaky'),
                note='base run + targeted reruns of rate-limited/serial-dependent tests; skipped = opt-in isolated-Identity (RUN_ISOLATED_TESTS) and screenshot-capture (RUN_SCREENSHOTS) tests')


def state():
    head = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    files = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '-m', '-o', '--exclude-standard', '--', 'backend', 'frontend'], capture_output=True, text=True).stdout.split('\n')
    h = hashlib.sha256()
    n = 0
    for rel in sorted(x for x in files if x):
        p = ROOT / rel
        if p.is_file() and 'evidence/regression-summary.json' not in rel.replace('\\', '/'):
            h.update(rel.encode()); h.update(p.read_bytes()); n += 1
    return dict(gitHead=head, changedOrUntrackedFiles=n, contentSha256=h.hexdigest())


if __name__ == '__main__':
    ut, up = junit('surefire'); it, ip = junit('failsafe')
    out = dict(generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), testedSourceState=state(), unit=ut, integration=it,
               playwright={**{k: pw(v) for k, v in (('buyerMocked', 'pw-buyer.json'), ('regression', 'pw-regression.json'), ('auth', 'pw-auth.json'), ('live', 'pw-b04.json'), ('batch03Live', 'pw-batch03.json'), ('legacyLive', 'pw-live.json'))},
                           'batch02Live': pw_merged('pw-batch02.json', [f'pw-b02-r{i}.json' for i in range(1, 9)] + ['pw-b02-gate.json'])},
               unitByClass=up, integrationByClass=ip)
    (EV / 'regression-summary.json').write_text(json.dumps(out, indent=2), encoding='utf-8')
    print(json.dumps({k: out[k] for k in ('testedSourceState', 'unit', 'integration', 'playwright')}, indent=2))
