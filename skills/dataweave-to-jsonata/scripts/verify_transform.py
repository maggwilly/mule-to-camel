#!/usr/bin/env python3
"""Compare the transformations of an application, sample by sample: the original .dwl on Mule CE, the translated .jsonata.

verify_transform.py <work/app> [--mule-home <Mule CE>] [--cache <folder>] [--part <list.json>]

analysis/transformations.json: [{"name": "x", "dwl": "dw/x.dwl", "jsonata": "x.jsonata",
  "samples": [{"payload": {...}, "vars": {...}, "envelope": {...}}]}]
--part checks another list alone, without requiring every .dwl to be declared: for translators working in parallel.
envelope: what the route gives to JSONata, when it differs from the payload. "error": true when both must fail.
Not JSONata: {"dwl": "dw/x.dwl", "via": "xslt:xslt/x.xsl", "reason": "..."}. It is not compared here: only the Citrus cases prove it.
"""
import argparse, json, os, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_functions import mule, jsonata, same, case_step, load_json
import host
from m2c import gate


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('work', type=Path); ap.add_argument('--mule-home', type=Path); ap.add_argument('--cache', type=Path, default=host.HOME / 'verify')
    ap.add_argument('--wait', type=int, default=240)
    ap.add_argument('--part', type=Path)
    a = ap.parse_args(); a.cache = a.cache.resolve(); a.cache.mkdir(parents=True, exist_ok=True)
    items = load_json(a.part or a.work / 'analysis/transformations.json'); src = a.work / 'mule-ce/src/main/resources'; dst = a.work / 'camel/src/main/resources/mapping'
    cases, problems = [], []
    # Written another way (XSLT, data format, shared class, Java bean): declared with its reason, proved by the Citrus cases only.
    other = [t for t in items if t.get('via')]; listed = {t['dwl'] for t in items}; items = [t for t in items if not t.get('via')]
    for t in other:
        if len(str(t.get('reason') or '')) < 20: problems.append(f"{t['dwl']}: via {t['via']} without a real reason")
        else: print(f"not compared, proved by the Citrus cases only: {t['dwl']} -> {t['via']}")
    for t in items:
        if len(t.get('samples') or []) < 2: problems.append(f"{t['name']}: at least two samples, one of them tricky")
        for n, s in enumerate(t['samples']): cases.append({'id': len(cases), 't': t, 's': s, 'label': f"{t['name']} sample {n + 1}", 'js': (dst / t['jsonata']).read_text(encoding='utf-8'), 'input': s.get('envelope', s.get('payload'))})
    for f in [] if a.part else src.rglob('*.dwl'):
        r = f.relative_to(src).as_posix()
        if '\n---' in f.read_text(encoding='utf-8') and r not in listed: problems.append(f'{r} has no declared translation')

    def fill(app):
        shutil.copytree(src, app, dirs_exist_ok=True, ignore=shutil.ignore_patterns('log4j2*.xml')); steps = []
        lit = lambda f, v: (app / f'c/{f}.dwl').write_text('%dw 2.0\noutput application/json\n---\n' + json.dumps(v), encoding='utf-8')
        for c in cases:
            i = c['id']; shutil.copyfile(src / c['t']['dwl'], app / f'c/o{i}.dwl'); lit(f'p{i}', c['s'].get('payload'))
            before = f'<set-payload value="#[${{file::c/p{i}.dwl}}]"/>'
            for k, v in (c['s'].get('vars') or {}).items(): lit(f'v{i}{k}', v); before += f'<set-variable variableName="{k}" value="#[${{file::c/v{i}{k}.dwl}}]"/>'
            before += f'<set-payload value="#[${{file::c/o{i}.dwl}}]"/>'
            (app / f'c/{i}.dwl').write_text('%dw 2.0\noutput application/json indent=false\n---\npayload\n', encoding='utf-8'); steps.append(case_step(i, before))
        return steps, ''

    if not cases: gate(problems, 'nothing to compare')
    js = jsonata([{k: c[k] for k in ('id', 'js', 'input')} for c in cases], a.cache); dw = mule(fill, host.mule_home(a.mule_home), a.cache, a.wait, unwrap=False)
    for c in cases:
        d, j = dw.get(c['id'], {'error': 'not executed'}), js[c['id']]
        ok = 'error' in d and 'error' in j if c['s'].get('error') else 'error' not in d and 'error' not in j and same(d['value'], j['value'])
        if not ok: problems.append(f"{c['label']}\n    dataweave {json.dumps(d, ensure_ascii=False)[:500]}\n    jsonata   {json.dumps({k: v for k, v in j.items() if k != 'id'}, ensure_ascii=False)[:500]}")
    gate(problems, f'{len(items)} transformations, {len(cases)} identical samples')


main()
