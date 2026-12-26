#!/usr/bin/env python3
"""Compare the transformations of an application, sample by sample: the original .dwl, and the Camel steps that replace it.

verify_transform.py <work/app> [--part <list.json>]     DataWeave CLI: a few seconds, to work with
verify_transform.py <work/app> --mule                   Mule CE itself: about 30 s, required once before closing the stage

analysis/transformations.json: [{"name": "x", "dwl": "dw/x.dwl", "jsonata": "x.jsonata", "samples": [...]}]
  "jsonata" is short for one step on mapping/<file>; any other chain is "steps": ["xj:identity?transformDirection=XML2JSON", "jsonata:…", "xslt-saxon:…"]
  sample: {"payload": {...}, "vars": {...}, "attributes": {...}, "error": {...}, "correlationId": "…", "envelope": {...}}
  a payload that is not JSON: {"payload": "<a/>", "mime": "application/xml"}. envelope: what the route gives to Camel, when it differs from the payload.
  {"expect": "error"} in a sample: both sides must fail
Not comparable (it needs the route itself): {"dwl": "dw/x.dwl", "via": "…", "reason": "…"}. Only the Citrus cases prove it.
--part checks another list alone, without requiring every .dwl to be declared: for translators working in parallel.
"""
import argparse, json, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
import host, transform
from verify_functions import mule, same, case_step
from m2c import gate, load_json, save_json

CONTEXT = ('vars', 'attributes', 'error', 'correlationId')
JSONATA = 'jsonata:mapping/{}?inputType=JsonString&outputType=JsonString&frameBinding=#dw'


def on_mule(cases, src, a):
    def fill(app):
        shutil.copytree(src, app, dirs_exist_ok=True, ignore=shutil.ignore_patterns('log4j2*.xml')); steps = []
        lit = lambda f, v: (app / f'c/{f}.dwl').write_text('%dw 2.0\noutput application/json\n---\n' + json.dumps(v), encoding='utf-8')
        for c in cases:
            i, s = c['id'], c['s']; shutil.copyfile(src / c['t']['dwl'], app / f'c/o{i}.dwl')
            if s.get('mime'): (app / f'c/p{i}.txt').write_text(s['payload'], encoding='utf-8', newline=''); (app / f'c/p{i}.dwl').write_text(f"%dw 2.0\noutput {s['mime']}\n---\nreadUrl('classpath://c/p{i}.txt', '{s['mime']}')\n", encoding='utf-8')
            else: lit(f'p{i}', s.get('payload'))
            before = f'<set-payload value="#[${{file::c/p{i}.dwl}}]"/>'
            for k, v in (s.get('vars') or {}).items(): lit(f'v{i}{k}', v); before += f'<set-variable variableName="{k}" value="#[${{file::c/v{i}{k}.dwl}}]"/>'
            before += f'<set-payload value="#[${{file::c/o{i}.dwl}}]"/>'
            text = transform.output_of((src / c['t']['dwl']).read_text(encoding='utf-8')) not in (None, 'application/json', 'application/java')
            (app / f'c/{i}.dwl').write_text('%dw 2.0\noutput application/json indent=false\n---\n' + ('payload.^raw as String\n' if text else 'payload\n'), encoding='utf-8'); steps.append(case_step(i, before))
        return steps, ''
    out = mule(fill, host.mule_home(a.mule_home), a.cache, a.wait, unwrap=False)
    return {i: r if 'error' in r else {'value': r['value'] if isinstance(r['value'], str) else json.dumps(r['value'])} for i, r in out.items()}


def on_cli(cases, src):
    def one(c):
        s = c['s']; ins = {'payload': (s['payload'], s['mime']) if s.get('mime') else s.get('payload'), **{k: s[k] for k in CONTEXT if k in s}}
        return c['id'], transform.dataweave((src / c['t']['dwl']).read_text(encoding='utf-8'), ins, src)
    with ThreadPoolExecutor(4) as ex: return dict(ex.map(one, cases))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('work', type=Path); ap.add_argument('--part', type=Path); ap.add_argument('--mule', action='store_true'); ap.add_argument('--mule-home', type=Path)
    ap.add_argument('--cache', type=Path, default=host.HOME / 'verify'); ap.add_argument('--wait', type=int, default=240)
    a = ap.parse_args(); a.cache = a.cache.resolve(); a.cache.mkdir(parents=True, exist_ok=True)
    items = load_json(a.part or a.work / 'analysis/transformations.json'); src = (a.work / 'mule-ce/src/main/resources').resolve(); res = a.work / 'camel/src/main/resources'
    cases, problems = [], []; other = [t for t in items if t.get('via')]; listed = {t['dwl'] for t in items}; items = [t for t in items if not t.get('via')]
    for t in other:
        if len(str(t.get('reason') or '')) < 20: problems.append(f"{t['dwl']}: via {t['via']} without a real reason")
        else: print(f"not compared, proved by the Citrus cases only: {t['dwl']} -> {t['via']}")
    for t in items:
        t['steps'] = t.get('steps') or [JSONATA.format(t['jsonata'])]
        if len(t.get('samples') or []) < 2: problems.append(f"{t['name']}: at least two samples, one of them tricky")
        for n, s in enumerate(t.get('samples') or []):
            body = s.get('envelope', s.get('payload')); cases.append({'id': len(cases), 't': t, 's': s, 'label': f"{t['name']} sample {n + 1}", 'steps': t['steps'], 'input': body if s.get('mime') and 'envelope' not in s else json.dumps(body, ensure_ascii=False)})
    for f in [] if a.part else src.rglob('*.dwl'):
        r = f.relative_to(src).as_posix()
        if '\n---' in f.read_text(encoding='utf-8') and r not in listed: problems.append(f'{r} has no declared translation')
    proof, out = a.work / 'analysis/verified-on-mule.json', []
    def prove():
        if a.mule and not a.part and not problems: save_json(proof, {'mule': host.MULE, 'compared': [c['label'] for c in cases], 'cli only': [c['label'] for c in out]})
    if a.mule and not a.part: proof.unlink(missing_ok=True)
    if not cases: prove(); gate(problems, 'nothing to compare')
    if not a.mule:
        out = [c for c in cases if transform.output_of((src / c['t']['dwl']).read_text(encoding='utf-8')) in ('application/csv', 'text/csv')]; cases = [c for c in cases if c not in out]
        if out: print(f'{len(out)} sample(s) with CSV output: the CLI does not write CSV like Mule, compared by --mule only')
        if not cases: gate(problems, 'nothing left to compare without --mule')
    if a.mule:   # Mule sets error, attributes and correlationId itself: they cannot be given to it
        out = [c for c in cases if set(c['s']) & set(CONTEXT[1:])]; cases = [c for c in cases if c not in out]
        if out: print(f'{len(out)} sample(s) with attributes, error or correlationId: compared with the CLI only')
    ref = {} if not cases else on_mule(cases, src, a) if a.mule else on_cli(cases, src); cam = transform.camel([{k: c[k] for k in ('id', 'steps', 'input')} for c in cases], res)
    for c in cases:
        d, j = ref.get(c['id'], {'error': 'not executed'}), cam[c['id']]
        ok = 'error' in d and 'error' in j if c['s'].get('expect') == 'error' else 'error' not in d and 'error' not in j and transform.equal(d['value'], j['value'], same)
        if not ok: problems.append(f"{c['label']}\n    dataweave {json.dumps(d, ensure_ascii=False)[:500]}\n    camel     {json.dumps({k: v for k, v in j.items() if k != 'id'}, ensure_ascii=False)[:500]}")
    prove()
    gate(problems, f"{len(items)} transformations, {len(cases)} identical samples on {'Mule CE' if a.mule else 'the DataWeave CLI'}")


main()
