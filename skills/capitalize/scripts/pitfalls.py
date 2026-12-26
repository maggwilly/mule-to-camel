#!/usr/bin/env python3
"""Memory of the difficulties met on the bench.

pitfalls.py match <log>...         cards whose symptom appears in these files (or - for standard input)
pitfalls.py check                  check the cards
pitfalls.py open <work>            errors from every application's runs that no card recognises, by frequency
"""
import re, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import PLUGIN, load_json, load_yaml, gate, fail


def main():
    if len(sys.argv) < 2: fail(__doc__)
    ps = load_yaml(PLUGIN / 'knowledge/pitfalls.yaml'); cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == 'check':
        bad, ids = [], set()
        for p in ps:
            miss = [k for k in ('id', 'match', 'cause', 'fix', 'skill', 'fixed') if k not in p]
            if miss: bad.append(f"{p.get('id')}: {', '.join(miss)} missing")
            if p.get('id') in ids: bad.append(f"{p['id']} is duplicated")
            ids.add(p.get('id'))
            try: re.compile(str(p.get('match')))
            except re.error as e: bad.append(f"{p.get('id')}: invalid pattern, {e}")
            if not (PLUGIN / 'skills' / str(p.get('skill'))).is_dir(): bad.append(f"{p.get('id')}: unknown skill {p.get('skill')}")
        gate(bad, f'{len(ps)} valid cards')
    if cmd == 'match' and args:
        text = '\n'.join(sys.stdin.read() if a == '-' else Path(a).read_text(encoding='utf-8', errors='replace') for a in args); n = 0
        for p in ps:
            m = re.search(p['match'], text)
            if m: n += 1; print(f"{p['id']} (skill {p['skill']}{', already handled' if p['fixed'] else ''})\n  seen: {text[max(0, m.start() - 40):m.end() + 60]!r}\n  cause: {p['cause']}\n  fix: {p['fix']}")
        if not n: print('no card: new difficulty, capitalise it once understood'); sys.exit(2)
        return
    if cmd == 'open' and args:
        c = Counter()
        for f in Path(args[0]).glob('*/runs/*/result.json'):
            for w in load_json(f).get('why', {}).values():
                if not any(re.search(p['match'], w) for p in ps): c[re.sub(r'\d+|"[^"]*"', '·', w.splitlines()[0] if w else '')[:160]] += 1
        for k, v in c.most_common(20): print(f'{v:4} {k}')
        return
    fail(__doc__)


main()
