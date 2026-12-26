#!/usr/bin/env python3
"""Find the part of a working example project to start from.

find.py search <word>...      parts that match: components (kafka, sql), EIPs (split, aggregate), file kinds (xslt, jsonata), any word
find.py for <work/app>        for each need of a Mule application, the best parts of the examples
find.py show <example>        files, routes and configuration of one example
find.py list                  the examples, by category
A part is a route, an error configuration, a bean, a mapping or a sheet, given as file:line so that only that part is read.
"""
import json, re, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import load_json, load_yaml, fail

HERE = Path(__file__).resolve().parents[1]; EX = HERE / 'examples'
KINDS = {'.jsonata': 'mapping', '.xsl': 'xslt', '.sql': 'sql', '.xsd': 'xsd', '.json': 'json-schema'}
EIPS = {'aggregate', 'choice', 'circuitBreaker', 'convertBodyTo', 'delay', 'doTry', 'enrich', 'filter', 'idempotentConsumer', 'loadBalance', 'loop', 'marshal', 'multicast', 'onCompletion', 'onException', 'pipeline',
        'pollEnrich', 'recipientList', 'redeliveryPolicy', 'removeHeaders', 'rest', 'routingSlip', 'script', 'split', 'throttle', 'throwException', 'transacted', 'unmarshal', 'wireTap', 'openApi', 'noErrorHandler'}
LANGS = {'groovy', 'jsonpath', 'xpath', 'jq', 'tokenize', 'xtokenize'}
# What a Mule element looks like in Camel, in search words.
NEEDS = {'core:scatter-gather': 'multicast aggregate', 'core:foreach': 'split', 'core:parallel-foreach': 'split aggregate', 'core:until-successful': 'redeliveryPolicy onException', 'core:choice': 'choice', 'core:try': 'doTry',
         'core:error-handler': 'onException', 'core:async': 'wireTap seda', 'core:scheduler': 'timer quartz', 'core:first-successful': 'circuitBreaker loadBalance', 'core:idempotent-message-validator': 'idempotentConsumer',
         'apikit:router': 'rest openApi', 'json:validate-schema': 'json-validator', 'xml-module:validate-schema': 'validator', 'ee/batch:job': 'split aggregate', 'batch:job': 'split aggregate', 'ee/core:cache': 'caffeine-cache',
         'xml-module:xslt-transform': 'xslt-saxon', 'xml-module:xpath-extract': 'xpath', 'wsc:consume': 'soap xpath xslt-saxon', 'http:listener': 'platform-http rest', 'http:request': 'http'}


def parts():
    out = []
    for ex in sorted(p for p in EX.iterdir() if (p / 'pom.xml').exists()):
        res = ex / 'src/main/resources'; meta = load_json(ex / '.camel.json', {'': 0})
        for f in sorted(p for p in res.rglob('*') if p.is_file()):
            text = f.read_text(encoding='utf-8', errors='replace'); base = {'example': ex.name, 'title': meta.get('title', ex.name), 'category': meta.get('category', 'Start'), 'file': f}
            if not f.name.endswith('.camel.yaml'):
                if f.suffix in KINDS: out.append({**base, 'kind': KINDS[f.suffix], 'id': f.stem, 'line': 1, 'about': next((re.sub(r'^\W+|\W+$', '', l) for l in text.splitlines() if re.match(r'\s*(/\*|--|<!--)', l)), ''), 'uses': {KINDS[f.suffix], f.suffix[1:]}, 'text': text})
                continue
            for item in load_yaml(f) or []:
                kind, body = next(iter(item.items())); uses = set()
                if kind == 'beans':
                    for b in body: out.append({**base, 'kind': 'bean', 'id': b['name'], 'line': line(text, f"name: {b['name']}"), 'about': b.get('type', ''), 'uses': {'bean', b.get('scriptLanguage', 'bean')}, 'text': json.dumps(b)})
                    continue
                def walk(n):
                    if isinstance(n, dict):
                        for k, v in n.items():
                            if k in EIPS or k in LANGS: uses.add(k)
                            if k in ('marshal', 'unmarshal') and isinstance(v, dict): uses.update(x for x in v if x != 'id')
                            if isinstance(v, str) and k in ('uri', 'to', 'toD'):
                                s = re.match(r'([a-z][a-z0-9-]*):', v)
                                if s: uses.add(s[1])
                                elif '{{' in v or '${' in v: uses.add('http')
                            if k == 'aggregationStrategy': uses.add('aggregationStrategy')
                            walk(v)
                    elif isinstance(n, list): [walk(x) for x in n]
                walk(body); uses.add('rest' if kind == 'rest' else kind); i = body.get('id', kind) if isinstance(body, dict) else kind
                out.append({**base, 'kind': {'route': 'route', 'rest': 'rest', 'routeConfiguration': 'errors'}.get(kind, kind), 'id': i, 'line': line(text, f'id: {i}'), 'about': (body.get('description') or '') if isinstance(body, dict) else '', 'uses': uses, 'text': text})
    return out


def line(text, needle): return next((n for n, l in enumerate(text.splitlines(), 1) if needle in l), 1)


def rank(ps, words):
    """Exact use of a component or EIP counts most; then the description; then the body. A small part wins a tie: it is easier to reuse."""
    df = {w: sum(any(w == u.lower() for u in p['uses']) for p in ps) or 1 for w in words}; rows = []
    for p in ps:
        uses = {u.lower() for u in p['uses']}; about = f"{p['id']} {p['about']} {p['example']} {p['title']}".lower(); hit, score = [], 0
        for w in words:
            if w in uses: score += 10 + 20 / df[w]; hit.append(w)
            elif re.search(rf'\b{re.escape(w)}', about): score += 5; hit.append(w)
            elif w in p['text'].lower(): score += 1; hit.append(w)
        if hit: rows.append((len(hit), score - len(p['text']) / 20000, hit, p))
    return sorted(rows, key=lambda r: (-r[0], -r[1], str(r[3]['file'])))


def show(row):
    _, _, hit, p = row; print(f"{p['file'].relative_to(HERE).as_posix()}:{p['line']}  [{p['kind']} {p['id']}] matches {', '.join(hit)}"); print(f"    {(p['about'] or p['title'])[:230]}")


def needs(work):
    """Search words per need, from the dependency map and the inventory."""
    inv = load_json(work / 'analysis/inventory.json'); dep = load_json(work / 'analysis/dependencies.json'); out = {}; kinds = {e['kind'] for e in inv['elements']}
    for k in sorted(kinds):
        if k in NEEDS: out[k] = NEEDS[k].lower().split()
    for r in dep['rows']:
        if r['name'] not in out and not r['name'].startswith(('core:', 'mule-', 'ee/core:')) and r['type'] != 'none':
            c = [x['name'].lower() for x in r['camel'] if x['name'] not in ('jsonata', 'platform-http', 'http', 'direct', 'log')]
            if c: out[r['name']] = c
    for d in inv.get('dataweave', []): out.setdefault('DataWeave', ['mapping', 'jsonata'])
    return out


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ('search', 'for', 'show', 'list') or a[0] != 'list' and len(a) < 2: fail(__doc__)
    ps = parts()
    if a[0] == 'list':
        cats = defaultdict(dict)
        for p in ps: cats[p['category']][p['example']] = p['title']
        for c, m in sorted(cats.items()): print(c); [print(f'  {k:32} {t}') for k, t in sorted(m.items())]
    elif a[0] == 'show':
        mine = [p for p in ps if p['example'] == a[1]]
        if not mine: fail(f'no example {a[1]}; see find.py list')
        print(f"{mine[0]['title']} ({mine[0]['category']})"); [print(f"  {p['file'].relative_to(EX / a[1]).as_posix()}:{p['line']}  [{p['kind']} {p['id']}] {', '.join(sorted(p['uses']))}") for p in mine]
        print(f'  src/main/resources/application.properties\n  docs/{a[1]}.md, docs/{a[1]}.how-to-use.md')
    elif a[0] == 'search':
        rows = rank(ps, [w.lower() for w in a[1:]])
        if not rows: print('no part matches: try a component of catalog/camel-quarkus.json or an EIP name'); sys.exit(2)
        [show(r) for r in rows[:8]]
    else:
        for need, words in needs(Path(a[1])).items():
            rows = [r for r in rank(ps, words) if any(w in {u.lower() for u in r[3]['uses']} for w in words)][:2]; print(f"\n## {need} -> {' '.join(words)}")
            [show(r) for r in rows] or print('    no example')


main()
