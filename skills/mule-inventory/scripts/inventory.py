#!/usr/bin/env python3
"""List everything a Mule 4 application contains: inventory.py <application> <work/app>

Writes analysis/inventory.json. Each element gets a stable identifier (flow/path) that the
other stages quote. The gate closes when a file is unreadable or a reference leads nowhere.
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import parse, mule_files, save_json, load_yaml, gate, fail
import xml.etree.ElementTree as ET

FLOWS = {'core:flow', 'core:sub-flow', 'ee/batch:job', 'batch:job'}
HANDLERS = {'core:on-error-continue', 'core:on-error-propagate', 'core:on-error'}
ROUTERS = {'core:choice', 'core:scatter-gather', 'core:first-successful', 'core:round-robin'}
SCOPES = {'core:try', 'core:foreach', 'core:parallel-foreach', 'core:until-successful', 'core:async', 'ee/core:cache'}
# Settings elements: carried by their parent, never a step.
SKIP_DOC = 'documentation'


def pom(app):
    f = app / 'pom.xml'
    if not f.exists(): return {}
    strip = lambda t: t.rpartition('}')[2]
    chain, cur = [], f
    while cur and cur.exists() and len(chain) < 6:
        root = ET.parse(cur).getroot(); chain.append(root)
        par = next((c for c in root if strip(c.tag) == 'parent'), None)
        rel = None
        if par is not None:
            r = next((c.text for c in par if strip(c.tag) == 'relativePath'), '../pom.xml')
            rel = (cur.parent / r) if r else None
            if rel and rel.is_dir(): rel = rel / 'pom.xml'
        cur = rel
    props = {}
    for root in reversed(chain):
        for p in root.iter():
            if strip(p.tag) == 'properties': props.update({strip(c.tag): (c.text or '').strip() for c in p})
    sub = lambda s: re.sub(r'\$\{([^}]+)\}', lambda m: props.get(m[1], m[0]), s or '')
    managed, deps = {}, {}
    for i, root in enumerate(chain):
        parents = {c: p for p in root.iter() for c in p}
        for d in root.iter():
            if strip(d.tag) != 'dependency': continue
            v = {strip(c.tag): sub((c.text or '').strip()) for c in d if len(c) == 0}
            up = parents.get(parents.get(d)); key = (v.get('groupId'), v.get('artifactId'))
            if up is not None and strip(up.tag) == 'dependencyManagement': managed.setdefault(key, v)
            elif up is not None and strip(up.tag) == 'project': deps.setdefault(key, v)
    return {'properties': props, 'dependencies': [{**managed.get(k, {}), **v} for k, v in deps.items()]}


def main():
    if len(sys.argv) != 3: fail(__doc__)
    app, work = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    if not (app / 'src/main/mule').exists(): fail(f'{app}: no src/main/mule (Mule 4 project expected; Mule 3: src/main/app)')
    problems, flows, elements, configs, handlers, properties = [], [], [], [], [], []
    res = app / 'src/main/resources'
    for f in mule_files(app):
        rel = f.relative_to(app).as_posix()
        try: root = parse(f.read_bytes())
        except Exception as e: problems.append(f'{rel} is unreadable: {e}'); continue
        for top in root.children:
            if SKIP_DOC in top.kind or top.kind == 'core:import': continue
            name = top.attr('name') or top.attr('file') or top.kind
            base = {'file': rel, 'line': top.line}
            if top.kind in FLOWS:
                counter = {}
                def visit(n, owner, path):
                    for c in n.children:
                        if SKIP_DOC in c.kind: continue
                        i = counter[path] = counter.get(path, 0) + 1
                        eid = f'{path}/{i}-{c.local}'
                        # a child in the same namespace as a connector (http:headers in http:request) is a parameter
                        param = owner is not None and c.ns == owner.ns and not c.ns.endswith('/core')
                        if not param:
                            elements.append({'id': eid, 'kind': c.kind, 'flow': name, 'doc': c.attr('doc:name'), **base, 'line': c.line,
                                'attrs': {k: v for k, v in c.attrs.items() if not k.startswith(('doc:', 'xmlns'))},
                                'params': [{'kind': p.kind, 'attrs': {k: v for k, v in p.attrs.items() if not k.startswith('doc:')}, 'text': p.text.strip()}
                                           for p in c.walk() if p is not c and p.ns == c.ns] if not c.ns.endswith('/core') else [],
                                'text': c.text.strip() or None})
                        visit(c, owner if param else c, eid)
                visit(top, None, name)
                mine = [e for e in elements if e['flow'] == name and e['file'] == rel]
                kids = [c for c in top.children if SKIP_DOC not in c.kind]
                first = kids[0] if kids else None
                is_source = top.kind == 'core:flow' and first is not None and (first.kind == 'core:scheduler' or re.search(r'listener|subscriber|^on-|replay|receiv|consumer$', first.local))
                eh = next((c for c in kids if c.kind == 'core:error-handler'), None)
                m = re.match(r'(get|post|put|patch|delete|head|options|trace):(\\.*?)(?::(.+?))?(?::([^:]+))?$', name)
                flows.append({'name': name, 'kind': top.kind, **base, 'source': mine[0]['id'] if is_source and mine else None, 'steps': len(mine),
                    'calls': sorted({e['attrs'].get('name', '') for e in mine if e['kind'] == 'core:flow-ref'}),
                    'errorHandler': (eh.attr('ref') or 'local') if eh is not None else None,
                    'initialState': top.attr('initialState'), 'maxConcurrency': top.attr('maxConcurrency'),
                    'operation': {'method': m[1], 'path': re.sub(r'\(([^)]+)\)', r'{\1}', m[2].replace('\\', '/')), 'contentType': (m[3] or '').replace('\\', '/') or None} if m else None})
            elif top.kind == 'core:error-handler':
                handlers.append({'name': name, **base, 'handlers': [{'kind': h.kind, 'line': h.line, 'attrs': {k: v for k, v in h.attrs.items() if not k.startswith('doc:')},
                    'calls': [x.attr('name') for x in h.walk() if x.kind == 'core:flow-ref']} for h in top.children if h.kind in HANDLERS]})
            elif top.kind in ('core:configuration-properties', 'core:global-property') or 'secure-properties' in top.kind:
                properties.append({'kind': top.kind, 'file': top.attr('file'), 'name': top.attr('name'), 'value': top.attr('value'), 'line': top.line, 'in': rel})
            else:
                configs.append({'kind': top.kind, 'name': name, **base, 'tree': [{'kind': x.kind, 'attrs': {k: v for k, v in x.attrs.items() if not k.startswith(('doc:', 'xmlns'))}} for x in top.walk()]})
    names = {f['name'] for f in flows}
    for e in elements:
        t = e['attrs'].get('name', '')
        if e['kind'] == 'core:flow-ref' and '#[' not in t and '${' not in t and t not in names: problems.append(f"{e['file']}:{e['line']} flow-ref to {t} not found")
        r = e['attrs'].get('config-ref')
        if r and '${' not in r and '#[' not in r and r not in {c['name'] for c in configs}: problems.append(f"{e['file']}:{e['line']} config-ref {r} not found (shared Mule domain?)")
    dynamic = [e['id'] for e in elements if e['kind'] == 'core:flow-ref' and '#[' in e['attrs'].get('name', '')]
    reach, todo = set(), [f['name'] for f in flows if f['source'] or f['operation'] or f['kind'] != 'core:flow' and f['kind'] != 'core:sub-flow']
    todo += [c for h in handlers for x in h['handlers'] for c in x['calls']]
    while todo:
        n = todo.pop()
        if n in reach: continue
        reach.add(n); todo += next((f['calls'] for f in flows if f['name'] == n), [])
    rx = re.compile(r'\$\{(?!file::)([\w.\-:]+)\}|\bp\([\'"]([^\'"]+)[\'"]\)|Mule::p\([\'"]([^\'"]+)')
    used = {}
    for f in [*mule_files(app), *res.rglob('*.dwl')]:
        for m in rx.finditer(f.read_text(encoding='utf-8', errors='replace')): used.setdefault(m[1] or m[2] or m[3], set()).add(f.relative_to(app).as_posix())
    def flat(d, p=''):
        for k, v in (d or {}).items():
            if isinstance(v, dict): yield from flat(v, f'{p}{k}.')
            else: yield f'{p}{k}'
    defined = {p['name'] for p in properties if p['kind'] == 'core:global-property'}
    for f in [*res.rglob('*.yaml'), *res.rglob('*.yml'), *res.rglob('*.properties')]:
        if 'api' in f.relative_to(res).parts[:1]: continue
        try:
            if f.suffix == '.properties': defined |= {l.split('=')[0].strip() for l in f.read_text(encoding='utf-8').splitlines() if '=' in l and l[0] not in '#!'}
            else: defined |= set(flat(load_yaml(f)))
        except Exception as e: problems.append(f'{f.relative_to(app)} is unreadable: {e}')
    pre = lambda k: k.split('::')[-1]
    dw = []
    for f in sorted(res.rglob('*.dwl')) if res.exists() else []:
        t = f.read_text(encoding='utf-8', errors='replace')
        dw.append({'file': f.relative_to(res).as_posix(), 'lines': t.count('\n') + 1, 'output': (re.search(r'^\s*output\s+(\S+)', t, re.M) or [None, None])[1],
                   'imports': re.findall(r'^\s*import\s+(?:.*?\sfrom\s+)?(\S+)', t, re.M), 'module': not re.search(r'^---', t, re.M)})
    inline = [{'element': e['id'], 'where': k, 'expr': v} for e in elements for k, v in [*e['attrs'].items(), ('text', e['text'] or ''), *((p['kind'], p['text']) for p in e['params'])]
              if v and '#[' in v and re.search(r'\b(map|filter|reduce|groupBy|orderBy|pluck|mapObject|output)\b|\+\+|---', v) and '${file::' not in v]
    api = [f.relative_to(app).as_posix() for f in sorted((res / 'api').rglob('*')) if f.is_file()] if (res / 'api').exists() else []
    p = pom(app); art = app / 'mule-artifact.json'
    import json
    inv = {'app': app.name, 'muleArtifact': json.loads(art.read_text(encoding='utf-8')) if art.exists() else None,
        'flows': flows, 'elements': elements, 'errorHandlers': handlers, 'configs': configs, 'propertySources': properties,
        'properties': {'used': {k: sorted(v) for k, v in sorted(used.items())}, 'undefined': sorted(k for k in used if pre(k) not in defined)},
        'dataweave': {'files': dw, 'inline': inline}, 'contracts': api,
        'contractFormats': sorted({'raml' if a.endswith('.raml') else 'wsdl' if a.endswith('.wsdl') else 'openapi' for a in api if re.search(r'\.(raml|wsdl)$', a) or re.search(r'(?m)^\s*"?openapi"?\s*:', (app / a).read_text(encoding='utf-8', errors='replace')[:4000])}),
        'dependencies': p.get('dependencies', []), 'java': [f.relative_to(app).as_posix() for f in (app / 'src/main/java').rglob('*.java')],
        'domain': 'domain' in str(p.get('dependencies', '')).lower() and any(d.get('classifier') == 'mule-domain' for d in p['dependencies']),
        'munit': [f.relative_to(app).as_posix() for f in (app / 'src/test/munit').rglob('*.xml')],
        'dynamicFlowRefs': dynamic, 'unreachable': sorted(names - reach) if not dynamic else []}
    save_json(work / 'analysis/inventory.json', inv)
    print(f"{len(flows)} flows, {len(elements)} elements, {len(configs)} configurations, {len(dw)} DataWeave files, {len(inline)} inline scripts, {len(used)} properties")
    for k in ('unreachable', 'dynamicFlowRefs'):
        if inv[k]: print(f'to look at, {k}: {", ".join(inv[k])}')
    if inv['properties']['undefined']: print('to provide at startup: ' + ', '.join(inv['properties']['undefined']))
    gate(problems, 'complete inventory')


main()
