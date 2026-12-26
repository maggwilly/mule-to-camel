#!/usr/bin/env python3
"""Write the Citrus tests from analysis/test-cases.yaml: generate.py <work/app>

YAML only: tests/TC-*.citrus.yaml and tests/servers.yaml. The Java launcher is shared, in bench/citrus-runner.
Refuses to write when baseline/LOCK exists. Case format: test-case-design/references/test-cases.md
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
import yaml
from m2c import load_yaml, fail, gate



class Q(str): pass
yaml.add_representer(Q, lambda d, s: d.represent_scalar('tag:yaml.org,2002:str', str(s), style='|' if '\n' in s else '"'), Dumper=yaml.SafeDumper)


def body(v): return None if v is None else {'data': Q(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, indent=2))}


def request(r, ctype=True):
    q = {'path': Q(r['path'])}
    if r.get('query'): q['parameters'] = [{'name': k, 'value': Q(v)} for k, v in r['query'].items()]
    h = [{'name': k, 'value': Q(v)} for k, v in (r.get('headers') or {}).items()]
    if r.get('contentType') or ctype and r.get('body') is not None: q['contentType'] = r.get('contentType', 'application/json')
    if h: q['headers'] = h
    if r.get('body') is not None: q['body'] = body(r['body'])
    return {r['method'].upper(): q}


def response(r, expected=False):
    if r.get('error'): return {'headers': [{'name': 'citrus_http_status_code', 'value': Q("@matches('[45][0-9][0-9]')@")}]}   # handled, whatever the status and the body
    x = {'status': str(r['status'])}
    # expected: the type is checked only when the case asks for it, "; charset=UTF-8" varies between engines
    if r.get('contentType') or r.get('body') is not None and not expected: x['contentType'] = r.get('contentType', 'application/json')
    if r.get('headers'): x['headers'] = [{'name': k, 'value': Q(v)} for k, v in r['headers'].items()]
    if r.get('body') is not None: x['body'] = body(r['body'])
    return x


def case(c):
    acts, timeout = [], int(c.get('timeout', 20000))
    down = [b['server'] for b in c.get('backend') or [] if b.get('down')]
    acts += [{'stop': {'server': s}} for s in down]
    acts.append({'http': {'client': 'sut', 'sendRequest': {'fork': True, **request(c['when'])}}})
    for b in c.get('backend') or []:
        if b.get('down'): continue
        if b.get('noCall'): acts.append({'expectTimeout': {'endpoint': b['server'], 'wait': int(b.get('wait', 1500))}}); continue
        for _ in range(int(b.get('times', 1))):
            acts.append({'http': {'server': b['server'], 'receiveRequest': {'timeout': timeout, **request(b, False)}}})
            r = b['respond']
            if r.get('delay'): acts.append({'delay': {'milliseconds': str(r['delay'])}})
            acts.append({'http': {'server': b['server'], 'sendResponse': {'response': response(r)}}})
    t = c['then']; recv = {'timeout': timeout, 'response': response(t, True)}
    if t.get('jsonPath'): recv['validate'] = [{'jsonPath': [{'expression': Q(k), 'value': Q(v if isinstance(v, str) else json.dumps(v))} for k, v in t['jsonPath'].items()]}]
    acts.append({'http': {'client': 'sut', 'receiveResponse': recv}})
    doc = {'name': c['id'], 'description': c['title'], 'actions': acts}
    if c.get('variables'): doc['variables'] = [{'name': k, 'value': Q(v)} for k, v in c['variables'].items()]
    if down: doc['finally'] = [{'start': {'server': s}} for s in down]
    return doc


def main():
    if len(sys.argv) != 2: fail(__doc__)
    work = Path(sys.argv[1]); out = work / 'tests'
    if (work / 'baseline/LOCK').exists(): fail('the tests are frozen')
    doc = load_yaml(work / 'analysis/test-cases.yaml'); servers = doc.get('servers') or {}; problems = []
    for c in doc['cases']:
        for b in c.get('backend') or []:
            if b.get('server') not in servers: problems.append(f"{c['id']}: server {b.get('server')} is not in servers")
            elif not b.get('down') and not b.get('noCall') and 'respond' not in b: problems.append(f"{c['id']}: respond is missing")
    if problems: gate(problems, '')
    out.mkdir(parents=True, exist_ok=True)
    # A "manual" case is written by hand: neither deleted nor regenerated, but its file must exist.
    manual = {c['id'] for c in doc['cases'] if c.get('manual')}; lost = [i for i in sorted(manual) if not (out / f'{i}.citrus.yaml').exists()]
    if lost: gate([f'{i}: manual case without a tests/{i}.citrus.yaml file' for i in lost], '')
    for f in out.glob('TC-*.citrus.yaml'):
        if f.name.split('.')[0] not in manual: f.unlink()
    for c in [c for c in doc['cases'] if not c.get('manual')]: (out / f"{c['id']}.citrus.yaml").write_text(yaml.safe_dump(case(c), allow_unicode=True, sort_keys=False, width=140), encoding='utf-8')
    (out / 'servers.yaml').write_text(yaml.safe_dump(servers, sort_keys=False), encoding='utf-8')
    gate([], f"{len(doc['cases'])} Citrus tests written to {out}")


main()
