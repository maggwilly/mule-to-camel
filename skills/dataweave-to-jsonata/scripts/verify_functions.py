#!/usr/bin/env python3
"""Run every rule of references/functions.yaml in Mule CE and in JSONata, then compare.

verify_functions.py [--mule-home <Mule CE 4.x>] [--cache <folder>] [--skip-mule]
The runtime is copied into the cache: the original is never modified.
"""
import argparse, json, os, shutil, subprocess, sys, time, urllib.request
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import quoteattr
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
import host
from m2c import load_yaml, save_json, load_json, fail

HERE = Path(__file__).resolve().parent
JARS = {'jsonata.jar': 'com/dashjoin/jsonata/0.9.10/jsonata-0.9.10.jar',
        **{f'jackson-{a}.jar': f'com/fasterxml/jackson/core/jackson-{a}/2.18.2/jackson-{a}-2.18.2.jar' for a in ('core', 'annotations', 'databind')}}


def same(a, b):
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if num(a) and num(b): return Decimal(str(a)) == Decimal(str(b))
    if isinstance(a, dict) and isinstance(b, dict): return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list): return len(a) == len(b) and all(map(same, a, b))
    return type(a) is type(b) and a == b


def case_step(i, before=''):
    """One isolated case: its failure is logged and does not stop the next ones."""
    return f'''<try>{before}<set-variable variableName="r" value="#[${{file::c/{i}.dwl}}]"/>
<logger level="INFO" message="#[output text/plain --- 'CASE {i} ' ++ (vars.r.^raw as String)]"/>
<error-handler><on-error-continue logException="false"><logger level="INFO" message="#[output text/plain --- 'CASE {i} ERR ' ++ ((error.description default '') replace /\\s+/ with ' ')]"/></on-error-continue></error-handler></try>'''


def rules_app(rules, data, app):
    for r in rules:
        imp = f"import * from {r['imports']}\n" if r.get('imports') else ''
        (app / f"c/{r['id']}.dwl").write_text(f"%dw 2.0\n{imp}output application/json indent=false\n---\n{{v: {r['dw']}}}\n", encoding='utf-8')
    (app / 'c/input.dwl').write_text('%dw 2.0\noutput application/json\n---\n' + transform.dw_literal(data), encoding='utf-8')
    return [case_step(r['id']) for r in rules], '<set-payload value="#[${file::c/input.dwl}]"/>'


def mule(fill, home, cache, wait, unwrap=True, version=host.MULE, major=17):
    """Start Mule CE on a trial application written by fill(app) and return {id: value or error}."""
    run = host.mule_copy(home, cache / 'mule'); app = run / 'apps/verify'
    (app / 'c').mkdir(parents=True)
    steps, first = fill(app)
    # Short flows: a long run of try blocks in a single flow overflows the stack (MULE:CRITICAL).
    groups = [steps[i:i + 30] for i in range(0, len(steps), 30)]
    flows = '\n'.join(f'''<flow name="verify{i}"><scheduler><scheduling-strategy><fixed-frequency frequency="1" timeUnit="HOURS"/></scheduling-strategy></scheduler>
{first}
{chr(10).join(g)}
<logger level="INFO" message="CASES DONE"/></flow>''' for i, g in enumerate(groups))
    (app / 'verify.xml').write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<mule xmlns="http://www.mulesoft.org/schema/mule/core" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://www.mulesoft.org/schema/mule/core http://www.mulesoft.org/schema/mule/core/current/mule.xsd">
{flows}</mule>''', encoding='utf-8')
    save_json(app / 'META-INF/mule-artifact/mule-artifact.json', {
        'name': 'verify', 'minMuleVersion': '{}.{}.0'.format(*host.numbers(version)), 'requiredProduct': 'MULE', 'configs': ['verify.xml'],
        'classLoaderModelLoaderDescriptor': {'id': 'mule', 'attributes': {'exportedResources': []}},
        'bundleDescriptorLoader': {'id': 'mule', 'attributes': {'groupId': 'm2c', 'artifactId': 'verify', 'version': '1.0.0', 'type': 'jar', 'classifier': 'mule-application'}}})
    save_json(app / 'META-INF/mule-artifact/classloader-model.json', {
        'version': '1.2.0', 'artifactCoordinates': {'groupId': 'm2c', 'artifactId': 'verify', 'version': '1.0.0', 'type': 'jar', 'classifier': 'mule-application'}, 'dependencies': []})
    log = run / 'logs/mule-app-verify.log'
    p = host.mule_start(run, {}, cache / 'mule-console.log', major)
    text = ''
    try:
        limit = time.time() + wait
        while time.time() < limit:
            time.sleep(.5)
            text = log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''
            if text.count('LoggerMessageProcessor: CASES DONE') >= len(groups): break
            allm = (run / 'logs/mule.log'); m = allm.read_text(encoding='utf-8', errors='replace') if allm.exists() else ''
            if 'Failed to deploy artifact' in m + text or 'MULE:CRITICAL' in text or p.poll() is not None: break
        print(f'Mule stopped after {wait - limit + time.time():.0f} s, code {p.poll()}', file=sys.stderr)
    finally: host.stop(p)
    res = {}
    for line in text.splitlines():
        if 'LoggerMessageProcessor: CASE ' in line:
            _, _, rest = line.partition(': CASE '); i, _, v = rest.partition(' ')
            res[int(i)] = {'error': v[4:300]} if v.startswith('ERR') else {'value': json.loads(v)['v'] if unwrap else json.loads(v)}
    if not res: fail('Mule CE returned nothing: ' + '\n'.join(l for l in (text + '\n' + m).splitlines() if 'Message' in l or 'Caused by' in l or 'xpression' in l)[:3000])
    return res


def jsonata(cases, cache):
    for n, u in JARS.items():
        if not (cache / n).exists(): urllib.request.urlretrieve('https://repo1.maven.org/maven2/' + u, cache / n)
    exe = lambda n: str(host.java(17) / 'bin' / n)
    save_json(cache / 'in.json', cases); cp = os.pathsep.join(str(cache / x) for x in [*JARS, 'classes'])
    subprocess.run([exe('javac'), '-encoding', 'UTF-8', '-cp', cp, '-d', str(cache / 'classes'), str(HERE / 'JsonataRunner.java'), str(HERE.parent / 'templates/M2cFunctions.java')], check=True)
    subprocess.run([exe('java'), '-cp', cp, 'JsonataRunner', str(cache / 'in.json'), str(cache / 'jsonata.json')], check=True)
    return {x['id']: x for x in load_json(cache / 'jsonata.json')}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--mule-home', type=Path); ap.add_argument('--cache', type=Path, default=host.HOME / 'verify')
    ap.add_argument('--skip-mule', action='store_true')
    ap.add_argument('--wait', type=int, default=240, help='seconds given to Mule')
    a = ap.parse_args(); a.cache = a.cache.resolve(); a.cache.mkdir(parents=True, exist_ok=True)
    doc = load_yaml(HERE.parent / 'references/functions.yaml')
    rules = [dict(r, id=i) for i, r in enumerate(doc['rules']) if 'dw' in r]
    js = jsonata([{'id': r['id'], 'js': r['js'], 'input': doc['input']} for r in rules], a.cache)
    if a.skip_mule: dw = {int(k): v for k, v in load_json(a.cache / 'dataweave.json').items()}
    else:
        dw = mule(lambda app: rules_app(rules, doc['input'], app), host.mule_home(a.mule_home), a.cache, a.wait); save_json(a.cache / 'dataweave.json', dw)
    bad = []
    for r in rules:
        d, j = dw.get(r['id'], {'error': 'not executed'}), js[r['id']]
        x, y = d.get('value'), j.get('value')
        if r.get('compare') == 'json' and isinstance(x, str): x, y = json.loads(x), json.loads(y)
        if 'error' in d or 'error' in j or not same(x, y): bad.append((r, d, j))
    for r, d, j in bad:
        print(f"DIFFERENCE {r['fn']}\n   dw {r['dw']}\n      -> {json.dumps(d, ensure_ascii=False)[:260]}\n   js {r['js']}\n      -> {json.dumps({k: v for k, v in j.items() if k != 'id'}, ensure_ascii=False)[:260]}")
    print(f'{len(rules) - len(bad)} identical rule(s) out of {len(rules)}')
    sys.exit(2 if bad else 0)


if __name__ == '__main__':
    main()
