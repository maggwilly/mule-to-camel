#!/usr/bin/env python3
"""Tell in a few seconds whether an application fits the bench: preflight.py <application> [<work/app>]
preflight.py --all <folder>   triage a whole portfolio (looks for src/main/mule)

Verdicts: ce (runs on Mule CE after adaptation), review (batch, Enterprise module…), out (Mule 3, not an application).
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import PLUGIN, parse, mule_files, load_yaml, save_json, load_json, fail, gate


def examine(app):
    why, info = [], {}
    if (app / 'src/main/app').is_dir() and not (app / 'src/main/mule').is_dir(): return 'out', ['Mule 3 project: go through Mule Migration Assistant first'], info
    if not (app / 'src/main/mule').is_dir(): return 'out', ['no src/main/mule'], info
    rules = load_yaml(PLUGIN / 'catalog/mule-to-camel.yaml')['connectors']; ns, flows = {}, 0
    for f in mule_files(app):
        try: root = parse(f.read_bytes())
        except Exception as e: why.append(f'{f.name} is unreadable: {e}'); continue
        for n in root.walk():
            k = n.kind.rpartition(':')[0]; ns.setdefault(k, set()).add(n.local); flows += n.kind == 'core:flow'
    HANDLED = {'ee/core': {'transform', 'message', 'variables', 'set-payload', 'set-attributes', 'set-variable'}, 'api-gateway': None, 'secure-properties': None, 'ee/dw': None, 'ee/tracking': None}
    for k, tags in sorted(ns.items()):
        r = next((r for r in rules if re.fullmatch(r['match'], k, re.I)), None)
        if k == 'core': continue
        if r is None: why.append(f'{k}: module unknown to the catalogue')
        elif r.get('edition') == 'EE' and not (k in HANDLED and (HANDLED[k] is None or tags <= HANDLED[k])): why.append(f"{k} ({', '.join(sorted(tags)[:4])}): Enterprise, {r['note'] or 'simulate it or run it under licence'}")
    pom = (app / 'pom.xml').read_text(encoding='utf-8', errors='replace') if (app / 'pom.xml').exists() else ''
    if not pom: why.append('no pom.xml')
    if '<classifier>mule-domain</classifier>' in pom: why.append('depends on a Mule domain: deliver it with the application')
    art = load_json(app / 'mule-artifact.json', {}); info = {'flows': flows, 'modules': sorted(ns), 'minMuleVersion': art.get('minMuleVersion'), 'java': (app / 'src/main/java').is_dir()}
    return ('review' if why else 'ce'), why, info


def main():
    a = sys.argv[1:]
    if not a: fail(__doc__)
    if a[0] == '--all':
        apps = sorted({p.parents[2] for p in Path(a[1]).rglob('src/main/mule') if 'mule-ce' not in p.parts and 'target' not in p.parts} | {p.parents[2] for p in Path(a[1]).rglob('src/main/app') if p.is_dir()}); n = {}
        for p in apps:
            v, why, i = examine(p); n[v] = n.get(v, 0) + 1; print(f"{v:10} {p.name:32} {i.get('flows', 0):3} flows  {'; '.join(why)[:200]}")
        return print(f'{len(apps)} applications: ' + ', '.join(f'{c} {v}' for v, c in sorted(n.items())))
    v, why, i = examine(Path(a[0]))
    if len(a) > 1: save_json(Path(a[1]) / 'analysis/preflight.json', {'verdict': v, 'reasons': why, **i})
    gate(why, f"{Path(a[0]).name} fits the bench, {i.get('flows')} flows")


main()
