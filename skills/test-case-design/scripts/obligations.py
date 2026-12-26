#!/usr/bin/env python3
"""Establish what the tests must cover, then check the coverage.

obligations.py list  <work/app> [--contract <openapi>]   write analysis/obligations.json; contract/openapi.yaml of the application by default
obligations.py check <work/app>                          compare with analysis/test-cases.yaml
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import load_json, load_yaml, save_json, gate, fail


def answering_errors(inv):
    """Flows that only build an error answer: called by handlers, never by the normal course. Their wording is Camel's to choose."""
    calls = {f['name']: f['calls'] for f in inv['flows']}
    def reach(todo):
        seen = set()
        while todo:
            n = todo.pop()
            if n in calls and n not in seen: seen.add(n); todo += calls[n]
        return seen
    return reach([c for h in inv['errorHandlers'] for x in h['handlers'] for c in x['calls']]) - reach([f['name'] for f in inv['flows'] if f['source'] or f['operation']])


def listing(work, contract):
    inv, br, er = (load_json(work / f'analysis/{n}.json') for n in ('inventory', 'branches', 'errors'))
    aside = answering_errors(inv)
    obl = [{'id': b['id'], 'kind': b['kind'], 'at': b['at'], 'what': b['detail']} for b in br if b['flow'] not in aside]
    # Errors of one element handled by the same chain form a single obligation.
    groups = {}
    for e in er['errors']:
        # Refusals of the router (path, method, media type) belong to the platform; an invalid request is covered by the contract below.
        if e['type'].startswith('APIKIT:') and (contract or e['type'] != 'APIKIT:BAD_REQUEST') or e['flow'] in aside or e['type'] == 'MULE:EXPRESSION' and e['id'].partition('!')[0].endswith('-logger'): continue
        key = (e['id'].partition('!')[0], str([(h['scope'], h['kind'], h['line']) for h in e['handlers']])); groups.setdefault(key, []).append(e)
    for (eid, _), es in groups.items():
        sep = [e for e in es if e['type'].endswith((':CONNECTIVITY', ':TIMEOUT', ':RETRY_EXHAUSTED')) or es[0]['why'].startswith(('contract', 'raised'))]
        rest = [e for e in es if e not in sep]
        for e in sep: obl.append({'id': e['id'], 'kind': 'error', 'at': e['at'], 'what': e['type']})
        if rest: obl.append({'id': rest[0]['id'], 'kind': 'error', 'at': rest[0]['at'], 'what': rest[0]['type'] + (f' or another one with the same handling ({len(rest)})' if len(rest) > 1 else ''), 'types': [e['type'] for e in rest]})
    for f in inv['flows']:
        if f['source'] or f['operation']: obl.append({'id': f"{f['name']}#nominal", 'kind': 'nominal', 'at': f"{f['file']}:{f['line']}", 'what': 'successful call'})
    if contract:
        doc = load_yaml(contract)
        for p, ops in doc.get('paths', {}).items():
            for m, op in ops.items():
                if m not in ('get', 'post', 'put', 'patch', 'delete', 'head', 'options', 'trace'): continue
                for s in (s for s in op.get('responses', {}) if str(s)[0] in '123'): obl.append({'id': f'contract:{m.upper()} {p} {s}', 'kind': 'contract', 'at': str(contract), 'what': f'response {s}'})
                for q in [*ops.get('parameters', []), *op.get('parameters', [])]:
                    for k in (q.get('$ref') or '').split('/')[1:]: q = (doc if k == 'components' else q)[k]
                    if q.get('required') and q.get('in') != 'path': obl.append({'id': f"contract:{m.upper()} {p} without {q['name']}", 'kind': 'contract', 'at': str(contract), 'what': f"{q['in']} {q['name']} missing"})
                if (op.get('requestBody') or {}).get('required'): obl.append({'id': f'contract:{m.upper()} {p} invalid body', 'kind': 'contract', 'at': str(contract), 'what': 'body that violates the schema'})
    seen = {}; [seen.setdefault(o['id'], o) for o in obl]
    save_json(work / 'analysis/obligations.json', list(seen.values()))
    kinds = {}; [kinds.__setitem__(o['kind'], kinds.get(o['kind'], 0) + 1) for o in seen.values()]
    print(f"{len(seen)} obligations: " + ', '.join(f'{v} {k}' for k, v in sorted(kinds.items())))


def check(work):
    obl = {o['id']: o for o in load_json(work / 'analysis/obligations.json')}; doc = load_yaml(work / 'analysis/test-cases.yaml')
    problems, covered, ids = [], set(), set()
    for c in doc.get('cases') or []:
        if not re.fullmatch(r'TC-\d{3,}', str(c.get('id'))): problems.append(f"identifier TC-001 expected: {c.get('id')}")
        if c.get('id') in ids: problems.append(f"{c['id']} is duplicated")
        ids.add(c.get('id'))
        for k in ('title', 'when', 'then', 'covers'):
            if not c.get(k): problems.append(f"{c.get('id')}: {k} is missing")
        t = c.get('then') or {}; s = str(t.get('status', ''))
        if s in ('405', '406', '415'): problems.append(f"{c.get('id')}: a refusal of the HTTP layer ({s}) is not a case, delete it")
        elif s in ('400', '401', '429') or s.startswith('5'): problems.append(f"{c.get('id')}: a technical error ({s}) is written then: {{error: true}}, its status and its body are free")
        if t.get('error') and {'status', 'body', 'jsonPath', 'headers'} & set(t): problems.append(f"{c.get('id')}: then: {{error: true}} stands alone")
        for o in c.get('covers') or []:
            if o not in obl: problems.append(f"{c['id']} quotes an unknown obligation: {o}")
            covered.add(o)
    for w in doc.get('waived') or []:
        if len(str(w.get('reason') or '')) < 15: problems.append(f"waiver without a real reason: {w.get('id')}")
        if w.get('id') not in obl: problems.append(f"waiver on an unknown obligation: {w.get('id')}")
        covered.add(w.get('id'))
    problems += [f"not covered: {i} ({o['what']}, {o['at']})" for i, o in obl.items() if i not in covered]
    gate(problems, f"{len(ids)} cases cover {len(obl)} obligations, {len(doc.get('waived') or [])} of them waived with a reason")


a = sys.argv
if len(a) >= 3 and a[1] == 'list': listing(Path(a[2]), a[a.index('--contract') + 1] if '--contract' in a else next((f for f in [Path(a[2]) / 'contract/openapi.yaml'] if f.exists()), None))
elif len(a) == 3 and a[1] == 'check': check(Path(a[2]))
else: fail(__doc__)
