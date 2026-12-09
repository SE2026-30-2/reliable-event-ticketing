#!/usr/bin/env python3
"""Validate BA v2.0 structure/projections; does NOT execute application tests."""
from pathlib import Path
import json,csv,re,collections,hashlib,sys
p=Path(__file__).resolve().parent
load=lambda n:json.loads((p/n).read_text(encoding='utf-8'))
x=load('requirements.json'); F=x['requirements']; ac=[dict(requirement_id=f['requirement_id'],**a) for f in F for a in f['acceptance']]; checks=[]
def check(name,cond):
    checks.append({'check':name,'pass':bool(cond)})
    if not cond:print('FAIL:',name,file=sys.stderr)
ids=[f['requirement_id'] for f in F]; aid=[a['id'] for a in ac]; tids=[a['test_id'] for a in ac]; pd=[z['id'] for z in x['policy_decisions']]; nfr=[z['id'] for z in x['quality_attributes']]
check('70 unique FR and Feature IDs',len(ids)==len(set(ids))==70 and len(set(f['feature_id'] for f in F))==70)
check('16 domains',len(set(f['domain'] for f in F))==16)
check('18 unique policy IDs and every FR references valid policy',len(pd)==len(set(pd))==18 and all(f['policy_ids'] and set(f['policy_ids'])<=set(pd) for f in F))
check('12 unique NFR IDs',len(nfr)==len(set(nfr))==12)
check('210 unique AC and TC IDs',len(aid)==len(set(aid))==len(tids)==len(set(tids))==210)
check('Every FR maps to BO, story, three nonempty GWT cases',all(re.fullmatch(r'BO-0[1-8]',f['outcome']) and f['story_id']=='US-'+f['requirement_id'][3:] and len(f['acceptance'])==3 and all(all(a[k].strip() for k in ('given','when','then')) for a in f['acceptance']) for f in F))
check('Stable suffix chain',all(f['feature_id']=='FEAT-'+f['requirement_id'][3:] and f['acceptance_ids']==[a['id'] for a in f['acceptance']] and all(a['id']==f"AC-{f['requirement_id'][3:]}-{i:02}" and a['test_id']==a['id'].replace('AC-','TC-',1) for i,a in enumerate(f['acceptance'],1)) for f in F))
check('Only delegated policy decisions; no false implementation/test status',x['status']=='DECIDED_FOR_COURSE_SCOPE' and all(f['approval']=='DECIDED_FOR_COURSE_SCOPE' and f['implementation']=='UNKNOWN' and f['verification']=='NOT_RUN' for f in F) and all(a['result']=='NOT_RUN' for a in ac))
fp=load('features.json')['features']; check('Feature projection matches canonical',len(fp)==len(F) and all(all(v==f[k] for k,v in z.items()) for z,f in zip(fp,F)))
check('AC JSON projection matches canonical',load('machine-readable-ac.json')['acceptance']==ac)
with (p/'requirements-traceability.csv').open(encoding='utf-8-sig',newline='') as h: rt=list(csv.DictReader(h))
check('RTM 210 rows with exact FR/AC/TC mapping',len(rt)==210 and {(r['requirement'],r['acceptance'],r['planned_test']) for r in rt}=={(a['requirement_id'],a['id'],a['test_id']) for a in ac})
check('RTM evidence/status truthfulness',all(r['source_snapshot']==x['source_snapshot'] and r['implementation_status']=='UNKNOWN' and r['verification_status']=='NOT_RUN' and not r['evidence'] for r in rt))
esc=lambda s:str(s).replace('|','\\|').replace('\n','<br>')
accept=(p/'06-Acceptance.md').read_text(); srs=(p/'03-SRS.md').read_text()
def acrow(a):return '| '+' | '.join(map(esc,[a['id']+' / '+a['test_id'],a['given'],a['when'],a['then']]))+' |'
check('All exact canonical acceptance rows in Markdown AC pack',all(acrow(a) in accept for a in ac))
check('All exact canonical behavior and AC rows in FSD',all(esc(f['normative_behavior']) in (p/'functional'/f"{f['domain']}.md").read_text() and all(acrow(a) in (p/'functional'/f"{f['domain']}.md").read_text() for a in f['acceptance']) for f in F))
check('All canonical normative behavior in SRS',all(esc(f['normative_behavior']) in srs for f in F))
pol=(p/'20-Policy-Decisions.md').read_text(); check('All exact canonical policy decisions in decision log',all(esc(q['decision']) in pol for q in x['policy_decisions']))
check('30 unique business rules',len({r['id'] for r in load('business-rules.json')['rules']})==30)
gap=load('codex-handoff/gap-analysis-template.json'); layer_set={'DB','BE','API','WEB','MOBILE','QA'}
check('420 exact FR/layer skeleton rows, all UNKNOWN',len(gap['rows'])==420 and {(r['requirement_id'],r['layer']) for r in gap['rows']}=={(i,l) for i in ids for l in layer_set} and all(r['status']=='UNKNOWN' and not r['evidence'] for r in gap['rows']))
check('210 AC and 12 NFR audit template NOT_RUN',len(gap['acceptance'])==210 and {a['acceptance_id'] for a in gap['acceptance']}==set(aid) and all(a['verification']=='NOT_RUN' for a in gap['acceptance']) and {a['id'] for a in gap['quality_attributes']}==set(nfr) and all(a['verification']=='NOT_RUN' for a in gap['quality_attributes']))
check('Layer applicability defined',all(f['applicable_layers'] and set(f['applicable_layers'])<=layer_set and 'QA' in f['applicable_layers'] for f in F))
missing=[]
for q in p.rglob('*.md'):
    for target in re.findall(r'\]\(([^)]+)\)',q.read_text()):
        if target.startswith(('http://','https://','#','mailto:')):continue
        target=target.split('#',1)[0]
        if target and not (q.parent/target).exists():missing.append(str(q.relative_to(p))+': '+target)
check('Local Markdown links resolve',not missing)
if missing:print('Missing links',missing,file=sys.stderr)
# Optional schema validation when jsonschema installed, basic structural checks above always run.
try:
    import jsonschema
    jsonschema.validate(gap,load('codex-handoff/gap-analysis.schema.json')); check('Gap JSON schema validation',True)
except ImportError: pass
except Exception as e:check('Gap JSON schema validation',False); print(str(e),file=sys.stderr)
# Check manifest after generation if present.
if (p/'manifest.json').exists():
    m=load('manifest.json');check('Manifest counts match canonical',m['functional_requirements']==len(F) and m['acceptance_scenarios']==len(ac) and m['policy_decisions']==len(pd) and m['quality_attributes']==len(nfr) and m['traceability_rows']==len(rt))
    check('Canonical SHA-256 matches manifest',m['requirements_sha256']==hashlib.sha256((p/'requirements.json').read_bytes()).hexdigest())
    check('Manifest file count and hashes',m['files']==len([q for q in p.rglob('*') if q.is_file()]) and all((p/k).is_file() and hashlib.sha256((p/k).read_bytes()).hexdigest()==v for k,v in m['file_sha256'].items()))
print(json.dumps({'scope':'documentation structural validation only; no application tests','checks':checks,'passed':sum(c['pass'] for c in checks),'total':len(checks),'result':'PASS' if all(c['pass'] for c in checks) else 'FAIL'},ensure_ascii=False,indent=2))
sys.exit(0 if all(c['pass'] for c in checks) else 1)
