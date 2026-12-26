#!/usr/bin/env python3
"""Tell in a few seconds whether an application fits the bench: preflight.py <application> [<work/app>] [--mule <version>]
preflight.py --all <folder>   triage a whole portfolio (looks for src/main/mule)

The Mule version comes from the project (app.runtime of the POM, else minMuleVersion); --mule gives the one of production when the project is behind.

Verdicts: ce (runs on Mule CE after adaptation), review (batch, Enterprise module…), out (Mule 3, not an application).
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
import host
from m2c import PLUGIN, parse, mule_files, load_yaml, save_json, load_json, replacements, replacement, NS, fail, gate


def examine(app, asked=None, work=None):
    why, info = [], {}
    if (app / 'src/main/app').is_dir() and not (app / 'src/main/mule').is_dir(): return 'out', ['Mule 3 project: go through Mule Migration Assistant first'], info
    if not (app / 'src/main/mule').is_dir(): return 'out', ['no src/main/mule'], info
    rules = load_yaml(PLUGIN / 'catalog/mule-to-camel.yaml')['connectors']; ns, flows = {}, 0; custom = replacements(work)
    for f in mule_files(app):
        try: root = parse(f.read_bytes())
        except Exception as e: why.append(f'{f.name} is unreadable: {e}'); continue
        for n in root.walk():
            k = n.kind.rpartition(':')[0]; ns.setdefault(k, set()).add(n.local); flows += n.kind == 'core:flow'
    HANDLED = {'ee/core': {'transform', 'message', 'variables', 'set-payload', 'set-attributes', 'set-variable'}, 'api-gateway': None, 'secure-properties': None, 'ee/dw': None, 'ee/tracking': None}
    for k, tags in sorted(ns.items()):
        r = next((r for r in rules if re.fullmatch(r['match'], k, re.I)), None)
        if k == 'core' or replacement(custom, k if '://' in k else NS + k): continue
        if r is None: why.append(f'{k}: module unknown to the catalogue; if it is custom, write a rule in analysis/replacements.yaml')
        elif r.get('edition') == 'EE' and not (k in HANDLED and (HANDLED[k] is None or tags <= HANDLED[k])): why.append(f"{k} ({', '.join(sorted(tags)[:4])}): Enterprise, {r['note'] or 'simulate it or run it under licence'}")
    pom = (app / 'pom.xml').read_text(encoding='utf-8', errors='replace') if (app / 'pom.xml').exists() else ''
    if not pom: why.append('no pom.xml')
    if '<classifier>mule-domain</classifier>' in pom: why.append('depends on a Mule domain: deliver it with the application')
    art = load_json(app / 'mule-artifact.json', {}); info = {'flows': flows, 'modules': sorted(ns), 'minMuleVersion': art.get('minMuleVersion'), 'mule': runtime(app, asked, why), 'java': (app / 'src/main/java').is_dir()}
    return ('review' if why else 'ce'), why, info


def runtime(app, asked, why):
    """The Mule CE to test on: the version of the project, never a fixed one."""
    ver, src = (asked, 'given by the person') if asked else host.declared_mule(app); ce = host.ce_release(ver) if ver else None
    if not ver: why.append(f'{src}: give the production version with --mule')
    elif not ce: why.append(f'Mule {ver}: MuleSoft publishes no Mule CE of this line')
    return {'declared': ver, 'from': src, 'ce': ce, 'java': host.mule_java(ce, app) if ce else None}


def main():
    a = sys.argv[1:]; asked = None
    if '--mule' in a: i = a.index('--mule'); asked = a[i + 1] if len(a) > i + 1 else fail('--mule needs a version'); del a[i:i + 2]
    if not a: fail(__doc__)
    if a[0] == '--all':
        apps = sorted({p.parents[2] for p in Path(a[1]).rglob('src/main/mule') if 'mule-ce' not in p.parts and 'target' not in p.parts} | {p.parents[2] for p in Path(a[1]).rglob('src/main/app') if p.is_dir()}); n = {}
        for p in apps:
            v, why, i = examine(p); n[v] = n.get(v, 0) + 1; print(f"{v:10} {p.name:32} {i.get('flows', 0):3} flows  Mule {str((i.get('mule') or {}).get('declared')):8} {'; '.join(why)[:200]}")
        return print(f'{len(apps)} applications: ' + ', '.join(f'{c} {v}' for v, c in sorted(n.items())))
    v, why, i = examine(Path(a[0]), asked, a[1] if len(a) > 1 else None)
    if len(a) > 1: save_json(Path(a[1]) / 'analysis/preflight.json', {'verdict': v, 'reasons': why, **i})
    gate(why, f"{Path(a[0]).name} fits the bench, {i.get('flows')} flows, Mule CE {i['mule']['ce']} with JDK {i['mule']['java']} for the declared {i['mule']['declared']}" if not why else '')


main()
