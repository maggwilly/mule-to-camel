#!/usr/bin/env python3
"""Map each module and element type in use to its Camel target: map_dependencies.py <work/app>

Reads analysis/inventory.json, writes analysis/dependencies.json. The gate stays closed while a row has no target.
A project-specific decision goes in analysis/dependencies.decisions.yaml: {name: {camel: [...], reason: "..."}}.
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import PLUGIN, load_json, load_yaml, save_json, gate, fail


def main():
    if len(sys.argv) != 2: fail(__doc__)
    work = Path(sys.argv[1]); inv = load_json(work / 'analysis/inventory.json')
    cat = load_json(PLUGIN / 'catalog/camel-quarkus.json'); rules = load_yaml(PLUGIN / 'catalog/mule-to-camel.yaml')
    dec = work / 'analysis/dependencies.decisions.yaml'; dec = load_yaml(dec) or {} if dec.exists() else {}
    used = {}
    for e in inv['elements']: used.setdefault(e['kind'], []).append(e['id'])
    for c in inv['configs']:
        for t in c['tree'][:1]: used.setdefault(t['kind'], []).append(c['name'])
    for h in inv['errorHandlers']:
        used.setdefault('core:error-handler', []).append(h['name'])
        for x in h['handlers']: used.setdefault(x['kind'], []).append(h['name'])
    for p in inv['propertySources']: used.setdefault(p['kind'], []).append(p.get('file') or p.get('name') or '')
    rows, problems = [], []
    def add(name, what, uses, r):
        if name in dec: r = {**(r or {'type': 'workaround'}), **dec[name], 'decided': True}
        if not r: problems.append(f'{name} ({len(uses)} use(s)): no mapping; extend catalog/mule-to-camel.yaml with the capitalize skill'); r = {'type': 'unknown', 'camel': []}
        for c in r.get('camel', []):
            if c not in cat['entries']: problems.append(f'{name}: {c} is not in the catalogue')
        rows.append({'name': name, 'what': what, 'uses': uses, 'type': r['type'], 'edition': r.get('edition'), 'note': r.get('note') or r.get('reason'),
            'camel': [{'name': c, 'artifact': cat['entries'].get(c, {}).get('artifact'), 'native': cat['entries'].get(c, {}).get('native')} for c in r.get('camel', [])]})
    STRUCT = {'when', 'otherwise', 'route', 'scheduling-strategy', 'fixed-frequency', 'cron', 'error-mapping', 'reconnect', 'reconnect-forever', 'expression', 'redelivery-policy'}
    find = lambda n: next((r for r in rules['connectors'] if re.fullmatch(r['match'], n, re.I)), None)
    for kind, uses in sorted(used.items()):
        ns, _, local = kind.rpartition(':')
        if ns == 'core':
            if local not in STRUCT: add(kind, 'element', uses, rules['core'].get(local))
        else:
            r = find(ns)   # an operation can target one component of the module (http:request -> http)
            if r and local in r.get('ops', {}): r = {**r, 'camel': [r['ops'][local]]}
            add(kind, 'operation', uses, r)
    for d in inv['dependencies']:
        if d.get('scope') in ('test', 'provided') or d.get('classifier') in ('raml', 'oas', 'raml-fragment', 'mule-domain'): continue
        a = d.get('artifactId', '')
        if d.get('classifier') == 'mule-plugin': add(a, 'module', [d.get('version')], find(a))
        else: rows.append({'name': f"{d.get('groupId')}:{a}", 'what': 'Java library', 'uses': [d.get('version')], 'type': 'direct', 'edition': None, 'note': 'reused as is, to be checked under Java 21', 'camel': []})
    save_json(work / 'analysis/dependencies.json', {'camelQuarkus': cat['version'], 'camel': cat['camel'], 'quarkus': cat['quarkus'], 'rows': rows,
        'extensions': sorted({c['artifact'] for r in rows if r['what'] != 'module' for c in r['camel'][:1] if c['artifact']})})
    n = lambda t: sum(r['type'] == t for r in rows)
    print(f"{len(rows)} rows: {n('direct')} direct, {n('adapt')} to adapt, {n('workaround')} workarounds")
    for r in rows:
        if r['type'] == 'workaround' and not r.get('decided'): print(f"needs approval: {r['name']} -> {', '.join(c['name'] for c in r['camel']) or '-'}; {r['note']}")
    gate(problems, 'every element has a target')


main()
