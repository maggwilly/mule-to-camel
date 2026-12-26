#!/usr/bin/env python3
"""Link every possible error to the handler that receives it: error_map.py <work/app>

Writes analysis/errors.json. The gate closes when an error raised on purpose has neither a handler nor a decision.
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import load_json, load_yaml, save_json, gate, fail

HERE = Path(__file__).resolve().parents[1]
# Useful part of Mule's hierarchy: an error is also caught by its parents.
PARENT = {'CONNECTIVITY': 'ANY', 'RETRY_EXHAUSTED': 'CONNECTIVITY', 'TIMEOUT': 'ANY'}


def main():
    if len(sys.argv) != 2: fail(__doc__)
    work = Path(sys.argv[1]); inv = load_json(work / 'analysis/inventory.json')
    known = load_yaml(HERE / 'references/error-types.yaml')
    flows = {f['name']: f for f in inv['flows']}; shared = {h['name']: h for h in inv['errorHandlers']}
    default = next((t['attrs'].get('defaultErrorHandler-ref') for c in inv['configs'] if c['kind'] == 'core:configuration' for t in c['tree'][:1]), None)
    els = inv['elements']
    def local(scope):
        """Handlers set directly on a flow or a try block, in order."""
        eh = next((e for e in els if e['kind'] == 'core:error-handler' and e['id'].rpartition('/')[0] == scope), None)
        if not eh: return None
        if eh['attrs'].get('ref'): return shared.get(eh['attrs']['ref'], {}).get('handlers', [])
        return [{'kind': e['kind'], 'attrs': e['attrs'], 'line': e['line']} for e in els if e['id'].rpartition('/')[0] == eh['id']]
    def match(h, typ):
        if h['kind'] == 'core:on-error': return False
        if h['attrs'].get('when'): return None
        want = [t.strip() for t in h['attrs'].get('type', 'ANY').split(',')]
        ns, _, name = typ.partition(':'); names = {name, 'ANY'}
        while name in PARENT: name = PARENT[name]; names.add(name)
        return any(w == 'ANY' or w == typ or (w.partition(':')[0] in (ns, '*', 'MULE') and w.partition(':')[2] in names and (w.partition(':')[0] != 'MULE' or w.partition(':')[2] in ('ANY', 'CONNECTIVITY', 'RETRY_EXHAUSTED') and typ != w)) for w in want)
    rows, problems = [], []
    callers = {}
    for f in flows.values():
        for c in f['calls']: callers.setdefault(c, set()).add(f['name'])
    api = next((f['name'] for f in flows.values() if any(e['flow'] == f['name'] and e['kind'].endswith('apikit:router') for e in els)), None)
    def resolve(typ, eid, flow, seen=()):
        """Climb: try blocks, flow, callers, default handler, Mule's own default."""
        path = eid.rpartition('/')[0]; res = []
        while path and path != flow:
            if any(e['id'] == path and e['kind'] == 'core:try' for e in els):
                for h in local(path) or []:
                    m = match(h, typ)
                    if m is None: res.append((path, h, True)); continue
                    if m: res.append((path, h, False)); return res if h['kind'].endswith('continue') else res + up(typ, flow, seen)
            path = path.rpartition('/')[0]
        return res + up(typ, flow, seen)
    def up(typ, flow, seen):
        if flow in seen: return []
        f = flows[flow]; hs = local(flow)
        if hs is None and f['kind'] == 'core:flow' and default: hs = shared.get(default, {}).get('handlers')
        res = []
        for h in hs or []:
            m = match(h, typ)
            if m is None: res.append((flow, h, True)); continue
            if m:
                res.append((flow, h, False))
                if h['kind'].endswith('continue'): return res
                break
        for c in sorted(callers.get(flow, set()) | ({api} if f['operation'] and api and api != flow else set())): res += up(typ, c, (*seen, flow))
        return res
    for e in els:
        ns = e['kind'].partition(':')[0]; possible = []
        if e['kind'] == 'core:raise-error': possible = [(e['attrs'].get('type'), 'raised on purpose')]
        elif e['kind'] == 'core:until-successful': possible = [('MULE:RETRY_EXHAUSTED', 'retries exhausted')]
        elif e['kind'] == 'core:scatter-gather' or e['kind'] == 'core:parallel-foreach': possible = [('MULE:COMPOSITE_ROUTING', 'one route fails')]
        elif e['kind'].endswith('apikit:router'): possible = [(f'APIKIT:{t}', 'contract') for t in known['apikit']]
        elif ns in known['operations'] and e['id'] not in {f['source'] for f in inv['flows']}: possible = [(f"{known['operations'][ns]['namespace']}:{t}", 'connector') for t in known['operations'][ns]['types']]
        elif re.search(r'\$\{file::|#\[.*(---|\bas\b)', str(e['attrs']), re.S): possible = [('MULE:EXPRESSION', 'transformation')]
        maps = [p['attrs'] for p in e.get('params', []) if p['kind'].endswith('error-mapping')] + [c['attrs'] for c in els if c['kind'] == 'core:error-mapping' and c['id'].startswith(e['id'] + '/')]
        for t, why in possible:
            for m in maps:
                if m.get('sourceType', 'ANY') in ('ANY', t): t = m['targetType']; why += ', renamed by error-mapping'; break
            hs = resolve(t, e['id'], e['flow'])
            rows.append({'id': f"{e['id']}!{t}", 'type': t, 'why': why, 'at': f"{e['file']}:{e['line']}", 'flow': e['flow'],
                'handlers': [{'scope': s, 'kind': h['kind'].split(':')[1], 'types': h['attrs'].get('type', 'ANY'), 'when': h['attrs'].get('when'), 'uncertain': u, 'line': h.get('line')} for s, h, u in hs]})
            if why.startswith('raised') and not hs: problems.append(f"{e['file']}:{e['line']} {t} has no handler: Mule's default response, confirm that it is intended")
    save_json(work / 'analysis/errors.json', {'defaultHandler': default, 'errors': rows})
    print(f"{len(rows)} possible errors, {len({r['type'] for r in rows})} types, {sum(not r['handlers'] for r in rows)} without a handler")
    gate(problems, 'every error raised on purpose has a handler')


main()
