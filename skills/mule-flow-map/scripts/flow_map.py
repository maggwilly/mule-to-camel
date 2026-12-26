#!/usr/bin/env python3
"""Draw the flows and list the branches to cover: flow_map.py <work/app>

Writes analysis/flow-map.md (Mermaid) and analysis/branches.json (stable identifiers).
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import load_json, save_json, gate, fail


def main():
    if len(sys.argv) != 2: fail(__doc__)
    work = Path(sys.argv[1]); inv = load_json(work / 'analysis/inventory.json')
    els, flows = inv['elements'], inv['flows']; by = {e['id']: e for e in els}
    kids = lambda i: [e for e in els if e['id'].rpartition('/')[0] == i]
    out, branches = [], []
    def b(kind, e, detail): branches.append({'id': f"{e['id']}#{detail}", 'kind': kind, 'flow': e['flow'], 'at': f"{e['file']}:{e['line']}", 'detail': detail})
    for e in els:
        k = e['kind']; ch = kids(e['id'])
        if k == 'core:choice':
            for n, c in enumerate([c for c in ch if c['kind'] == 'core:when'], 1): b('choice', e, f"when {n}: {c['attrs'].get('expression', '')[:120]}")
            b('choice', e, 'otherwise' if any(c['kind'] == 'core:otherwise' for c in ch) else 'no condition is true')
        elif k in ('core:foreach', 'core:parallel-foreach'):
            for d in ('empty list', 'one element', 'several elements'): b('loop', e, d)
        elif k == 'core:until-successful':
            for d in ('success after a failure', 'retries exhausted'): b('retry', e, d)
        elif k == 'core:scatter-gather':
            for d in ('every route succeeds', 'one route fails'): b('parallel', e, d)
        elif k == 'core:first-successful':
            for d in ('first route', 'next route', 'all fail'): b('failover', e, d)
        elif k == 'core:round-robin': b('rotation', e, 'two calls in a row')
        elif k == 'core:async': b('async', e, 'effect observed after the response')
        elif k == 'core:idempotent-message-validator':
            for d in ('first message', 'duplicate'): b('idempotency', e, d)
        elif k == 'ee/core:cache':
            for d in ('not in the cache', 'in the cache'): b('cache', e, d)
        elif 'batch' in k and k.endswith(':step'):
            for d in ('record succeeds', 'record fails', 'accept filter'): b('batch', e, d)
        elif k.startswith('validation:'):
            for d in ('valid', 'invalid'): b('validation', e, d)
        elif k in ('db:select',):
            for d in ('no row', 'several rows'): b('read', e, d)
    ids = {f['name']: f'f{i}' for i, f in enumerate(flows)}
    esc = lambda s: re.sub(r'["\[\]{}<>|]', ' ', s)
    out += ['# Flow map', '', '## Overview', '', '```mermaid', 'flowchart LR']
    for f in flows:
        src = by.get(f['source'])
        if src: out.append(f"  s{ids[f['name']]}([\"{esc(src['kind'] + ' ' + (src['attrs'].get('path') or src['attrs'].get('destination') or src['attrs'].get('directory') or ''))}\"]) --> {ids[f['name']]}")
        out.append(f"  {ids[f['name']]}[\"{esc(f['name'])}\"]")
        for c in f['calls']:
            if c in ids: out.append(f"  {ids[f['name']]} --> {ids[c]}")
    systems = {}
    for e in els:
        ref = e['attrs'].get('config-ref')
        if ref and not e['kind'].startswith(('apikit', 'mule-apikit')) and e['id'] not in {f['source'] for f in flows}: systems.setdefault(ref, set()).add(e['flow'])
    for i, (s, fs) in enumerate(sorted(systems.items())):
        out.append(f'  x{i}[("{esc(s)}")]'); out += [f'  {ids[f]} --> x{i}' for f in sorted(fs)]
    router = next((f for f in flows if any(e['kind'].endswith('apikit:router') and e['flow'] == f['name'] for e in els)), None)
    if router: out += [f"  {ids[router['name']]} -.contract.-> {ids[f['name']]}" for f in flows if f['operation']]
    out += ['```', '']
    for f in flows:
        out += [f"## {f['name']}", '', f"`{f['file']}:{f['line']}`, {f['steps']} elements, errors: {f['errorHandler'] or 'default handler'}", '']
        for e in els:
            if e['flow'] != f['name']: continue
            d = e['id'][len(f['name']):].count('/') - 1
            a = ' '.join(f'{k}={v}' for k, v in e['attrs'].items() if k not in ('value', 'message'))[:140]
            out.append(f"{'  ' * d}- `{e['kind']}` {e['doc'] or ''} {'(' + a + ')' if a else ''}".rstrip())
        out.append('')
    (work / 'analysis/flow-map.md').write_text('\n'.join(out), encoding='utf-8')
    save_json(work / 'analysis/branches.json', branches)
    gate([], f'{len(flows)} flows drawn, {len(branches)} branches to cover')


main()
