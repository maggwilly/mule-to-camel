#!/usr/bin/env python3
"""Follow migrations: which project, which stage, what was done. One project at a time.

Run it in the workspace, the folder that holds input/, output/, steps/, work/ and state.json (or give --root <folder>).

state.py scan                              register the Mule projects of input/, at any depth
state.py show [project]                    all projects, or the stages of one
state.py next [project]                    what to do now: the current project, else the next one of the folder
state.py start <project> <stage>           open steps/<project>/<stage>.md
state.py done <project> <stage>            close it: evidence on disk and report filled in
state.py classify <project> --criterion <id> --reason <text> [--now]
                                           mark the project non-standard; --now: the stage cannot even be finished without a person
state.py approve <project> --by <name>     a person accepts what makes the project non-standard: it takes its turn again
state.py redeliver <project>               refresh the documents (*.md) of a delivery after an edit in work/; refuses any other change
state.py block <project> --reason <text>   set a project aside, the queue goes on;  unblock <project> puts it back

A standard project is approved automatically. A non-standard one (references/non-standard.yaml) waits for a person, and
never holds the others. The classification of every project is written in its REPORT.md and in output/REPORT.md.

Codes: 0 done, 1 refused, 3 nothing to do now (a person is awaited, or all is finished).
"""
import hashlib, re, shutil, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib')); sys.path.insert(0, str(Path(__file__).resolve().parent))
from m2c import french, load_json, save_json, fail
import criteria

# stage: (skills, evidence expected in work/<project>, control point whose approval is recorded)
STEPS = {
    'preflight': (['preflight'], ['analysis/preflight.json'], False),
    'inventory': (['mule-inventory'], ['analysis/inventory.json'], False),
    'adapt': (['mule-ce-adapt'], ['analysis/ce-adaptations.json', 'dist/mule/app.jar'], False),
    'map': (['mule-flow-map', 'mule-error-map', 'mule-log-map', 'camel-dependency-map'], ['analysis/flow-map.md', 'analysis/errors.json', 'analysis/logs.json', 'analysis/dependencies.json'], True),
    'cases': (['test-case-design'], ['analysis/obligations.json', 'analysis/test-cases.yaml'], True),
    'tests': (['citrus-author'], ['tests/servers.yaml'], False),
    'mule-green': (['bench-env', 'parity-run'], ['runs'], False),
    'freeze': (['baseline-freeze'], ['baseline/LOCK'], True),
    'contract': (['raml-to-openapi'], ['contract/openapi.yaml'], False),
    'translate': (['dataweave-to-jsonata'], ['analysis/transformations.json', 'analysis/verified-on-mule.json'], False),
    'camel': (['camel-project', 'camel-examples'], ['camel/pom.xml', 'dist/camel/quarkus-run.jar'], False),
    'parity': (['parity-run', 'parity-diagnose'], ['REPORT.md'], True),
}
SECTIONS = {'Done': 'what was done, with the exact last line of each gate', 'Worked around': 'what has no equivalent and what replaces it, or None', 'Remarks': 'doubts, defects found, decisions and who took them, what comes next, or None'}
HEAD, TAIL = '<!-- status: written by state.py -->', '<!-- end of status -->'
CHEAD, CTAIL = '<!-- classification: written by state.py -->', '<!-- end of classification -->'
cell = lambda t: str(t).replace('|', '\\|').replace('\n', ' ')
now = lambda: time.strftime('%Y-%m-%d %H:%M:%S')
AUTO = 'automatic'


class Follow:
    def __init__(self, root):
        self.root, self.file = root, root / 'state.json'; self.s = load_json(self.file) if self.file.exists() else {'current': None, 'projects': {}}

    def save(self):
        for n, p in self.s['projects'].items(): p['status'], p['stage'] = self.status(n); p['class'] = self.kind(n)
        tmp = self.file.with_suffix('.tmp'); save_json(tmp, self.s); tmp.replace(self.file)   # an interruption never leaves half a file
        self.summary()

    def project(self, name): return self.s['projects'].get(name) or fail(f'unknown project {name}: put it in input/ and run state.py scan')

    def marks(self, name, stage=None): return [m for m in self.s['projects'][name].get('exceptions', []) if stage in (None, m['stage'])]

    def open(self, name, stage=None): return [m for m in self.marks(name, stage) if not m.get('by')]

    def kind(self, name): return 'non-standard' if self.marks(name) else 'standard' if self.s['projects'][name]['stages'].get('preflight', {}).get('done') else 'not examined'

    def status(self, name):
        p = self.s['projects'][name]; st = p['stages']
        for k in STEPS:
            x, mine = st.get(k, {}), self.open(name, k)
            if x.get('done') and not mine: continue
            return ('blocked' if p.get('blocked') else 'waiting for approval' if x.get('done') or any(m.get('now') for m in mine) else 'to do' if not st else 'in progress' if self.s['current'] == name else 'to resume'), k
        return 'finished', None

    def sent(self, name):
        """Is the present delivery on RMIA Platform? Written by publish.py."""
        x = self.s['projects'][name].get('published') or {}; return 'no' if not x.get('at') else 'yes' if x['delivery'] == self.s['projects'][name].get('delivered') else 'older version'

    # -- report of a stage --------------------------------------------------
    def report(self, name, step): return self.root / 'steps' / name / f'{step}.md'

    def stamp(self, name, step):
        """Rewrite the status block and the final status of a report; the rest belongs to its author."""
        f = self.report(name, step); x = self.s['projects'][name]['stages'].get(step, {})
        if not f.exists(): return
        state = 'to redo: an earlier stage was done again' if not x else 'in progress' if not x.get('done') else 'finished' + (', non-standard, waiting for approval' if self.open(name, step) else ', approved automatically (standard)' if x.get('by') == AUTO else f", approved by {x['by']}" if x.get('by') else '')
        blocked = self.s['projects'][name].get('blocked')
        if blocked and not x.get('done'): state = f'blocked: {blocked}'
        head = '\n'.join([HEAD, '| | |', '|---|---|', f'| Project | {name} |', f'| Skills | {", ".join(STEPS[step][0])} |', f"| Started | {x.get('started', '')} |", f"| Finished | {x.get('done', '')} |", f'| Status | {state} |', TAIL])
        t = f.read_text(encoding='utf-8'); t = t[:t.index(HEAD)] + head + t[t.index(TAIL) + len(TAIL):]
        t = re.sub(r'\n## Final status\n.*\Z', '', t, flags=re.S).rstrip() + f'\n\n## Final status\n\n{state[0].upper() + state[1:]}\n'
        f.write_text(t, encoding='utf-8', newline='\n')

    def gaps(self, name, step):
        """Sections of a report left empty."""
        f = self.report(name, step)
        if not f.exists(): return list(SECTIONS)
        parts = dict(re.findall(r'^## (.+?)\n(.*?)(?=^## |\Z)', f.read_text(encoding='utf-8'), re.M | re.S)); return [k for k in SECTIONS if len(re.sub(r'<!--.*?-->', '', parts.get(k, ''), flags=re.S).strip()) < 4]

    # -- commands -----------------------------------------------------------
    def scan(self):
        base = self.root / 'input'; found = {}
        if not base.is_dir(): fail(f'{base} not found: put the Mule projects in it')
        for d in sorted(p.parents[2] for p in base.rglob('src/main/mule') if p.is_dir() and not {'target', '.mule', 'node_modules'} & set(p.relative_to(base).parts)):
            if d == base: fail('input/ is itself a Mule project: put it in a folder of its name')
            if d.name in found: fail(f'two projects are called {d.name}: {found[d.name]} and {d}; rename one of the folders')
            found[d.name] = d
        for n, d in found.items():
            src = d.relative_to(self.root).as_posix(); p = self.s['projects'].setdefault(n, {'stages': {}}); p['source'] = src
        for n in self.s['projects'].keys() - found.keys(): print(f'{n}: no longer in input/')
        self.save(); self.show()

    def show(self, name=None):
        if name:
            p = self.project(name); print(f"{name}: {self.status(name)[0]}, {self.kind(name)}" + (f" ({p['blocked']})" if p.get('blocked') else ''))
            for m in self.marks(name): print(f"  ! {m['stage']}, {m['criterion']}: {m['reason']} - " + (f"accepted by {m['by']}" if m.get('by') else 'WAITING FOR A PERSON'))
            for k, (skills, _, _) in STEPS.items():
                x = p['stages'].get(k, {}); mark = ('done' + (', APPROVAL PENDING' if self.open(name, k) else ', approved' if x.get('by') == AUTO else f", approved by {x['by']}" if x.get('by') else '')) if x.get('done') else 'in progress' if x else 'to do'
                print(f"  {k:12} {mark:32} {', '.join(skills)}")
            return
        for n, p in sorted(self.s['projects'].items()):
            st, k = self.status(n); print(f"{'>' if n == self.s['current'] else ' '} {n:32} {sum(bool(x.get('done')) for x in p['stages'].values()):2}/{len(STEPS)}  {st}{': ' + k if k else ''}{' [non-standard]' if self.marks(n) else ''}{' - ' + p['blocked'] if p.get('blocked') else ''}")

    def active(self):
        """The project that holds the queue: started, neither finished, nor set aside, nor waiting for a person."""
        c = self.s['current']; return c if c in self.s['projects'] and self.status(c)[0] == 'in progress' else None

    def next(self, name=None):
        name = name or self.active() or next((n for n in sorted(self.s['projects'], key=lambda n: (self.status(n)[0] == 'to do', n)) if self.status(n)[0] in ('to resume', 'to do')), None)
        if not name:
            self.show(); wait = [n for n in self.s['projects'] if self.status(n)[0] == 'waiting for approval']
            print(f"nothing left to do without a person: {', '.join(sorted(wait))}" if wait else 'nothing left to migrate'); sys.exit(3)
        p = self.project(name); st, k = self.status(name)
        if self.active() not in (None, name) and st not in ('finished', 'blocked', 'waiting for approval'): fail(f'{self.active()} is in progress: finish it, or set it aside with block. Projects are migrated one at a time')
        if st not in ('in progress', 'to resume', 'to do'): print(f"{name}: {st}" + (f' of {k}, see steps/{name}/{k}.md' if st == 'waiting for approval' else f": {p['blocked']}" if st == 'blocked' else '')); sys.exit(3)
        print(f"project  {name}\nstage    {k} ({list(STEPS).index(k) + 1}/{len(STEPS)}){', started' if p['stages'].get(k) else ''}\nskills   {', '.join(STEPS[k][0])}\nsource   {p['source']}\nwork     work/{name}\nreport   steps/{name}/{k}.md")

    def before(self, name, step):
        st = self.project(name)['stages']
        if self.s['projects'][name].get('blocked'): fail(f"{name} is blocked: {self.s['projects'][name]['blocked']}")
        for b in list(STEPS)[:list(STEPS).index(step)]:
            if not st.get(b, {}).get('done'): fail(f'{b} is not finished')
            if self.open(name, b): fail(f"non-standard at {b}, waiting for a person: {self.open(name, b)[0]['reason']}")

    def start(self, name, step):
        self.before(name, step)
        if self.active() not in (None, name): fail(f'{self.active()} is in progress: projects are migrated one at a time')
        st = self.s['projects'][name]['stages']; self.s['current'] = name; st[step] = {'started': now()}; f = self.report(name, step); f.parent.mkdir(parents=True, exist_ok=True); (self.root / 'work' / name).mkdir(parents=True, exist_ok=True)
        later = list(STEPS)[list(STEPS).index(step) + 1:]
        for k in later: st.pop(k, None)   # redoing a stage invalidates the following ones
        if not f.exists(): f.write_text(f'# {name}, {step} stage\n\n{HEAD}\n{TAIL}\n' + ''.join(f'\n## {k}\n\n<!-- {v} -->\n' for k, v in SECTIONS.items()), encoding='utf-8', newline='\n')
        self.save(); [self.stamp(name, k) for k in (step, *later)]; print(f'steps/{name}/{step}.md')

    def done(self, name, step):
        self.before(name, step); x = self.s['projects'][name]['stages'].get(step) or fail(f'{step} is not started'); w = self.root / 'work' / name
        if any(m.get('now') for m in self.open(name, step)): fail(f'{step} waits for a person: state.py approve {name} --by <name>')
        miss = [p for p in STEPS[step][1] if not (w / p).exists()]
        if miss: fail(f'missing evidence: {", ".join(miss)}')
        empty = self.gaps(name, step)
        if empty: fail(f'steps/{name}/{step}.md: fill in {", ".join(empty)} (write None when there is nothing)')
        docs = [self.report(name, step)] + ([w / 'REPORT.md', w / 'camel/TRACE.md'] if step == 'parity' else []); fr = [d.name for d in docs if d.exists() and french(d.read_text(encoding='utf-8'))]
        if fr: fail(f'write in English: {", ".join(fr)}')
        p = self.s['projects'][name]; found = criteria.detect(w, step); known = {(m['criterion'], m['reason']) for m in self.marks(name, step)}
        p['exceptions'] = [m for m in self.marks(name) if not (m['stage'] == step and m['found'] == 'script' and (m['criterion'], m['reason']) not in found)]   # a stage done again may have removed the cause
        for c, why in found:
            if (c, why) not in known: self.mark(name, step, c, why, 'script')
        if step == 'parity': self.deliver(name, w)
        x['done'] = now(); x.pop('by', None)
        if STEPS[step][2] and not self.open(name): x['by'] = AUTO
        self.save(); self.stamp(name, step); self.show(name)

    def deliver(self, name, w):
        """The proven project goes to output/<project>. A delivery changed since is never overwritten."""
        runs = sorted(w.glob('runs/*-camel/result.json')) or fail('no run on Camel'); red = [k for k, v in load_json(runs[-1])['cases'].items() if v != 'passed']; rep = (w / 'REPORT.md').read_text(encoding='utf-8'); hidden = [k for k in red if k not in rep]
        if hidden: fail(f'red on Camel and not explained in REPORT.md: {", ".join(hidden)}')
        self.explain(name, w / 'REPORT.md'); out = self.root / 'output' / name; p = self.s['projects'][name]
        if out.exists() and digest(out) != p.get('delivered'): fail(f'output/{name} was not written by this tool, or was changed since: move it away first')
        if out.exists(): shutil.rmtree(out)
        shutil.copytree(w / 'camel', out, ignore=shutil.ignore_patterns('target')); shutil.copyfile(w / 'REPORT.md', out / 'REPORT.md'); p['delivered'] = digest(out); print(f'delivered in output/{name}')

    def redeliver(self, name):
        """Documents only: the approval given on the proven code stays valid."""
        p = self.project(name); w = self.root / 'work' / name; out = self.root / 'output' / name
        if not out.exists() or not p.get('delivered'): fail(f'{name} is not delivered yet')
        docs = {'REPORT.md': w / 'REPORT.md', **{f.name: f for f in (w / 'camel').glob('*.md')}}
        fr = [n for n, f in docs.items() if french(f.read_text(encoding='utf-8'))]
        if fr: fail(f'write in English: {", ".join(fr)}')
        files = lambda d: {f.relative_to(d).as_posix(): f.read_bytes() for f in d.rglob('*') if f.is_file() and 'target' not in f.relative_to(d).parts}
        code = lambda d: {k: v for k, v in files(d).items() if '/' in k or not k.endswith('.md') and k != 'TRACE.yaml'}   # TRACE.yaml: the trace of older deliveries
        a, b = code(w / 'camel'), code(out); other = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
        if other: fail(f'not only documents changed: {", ".join(other[:5])}. Redo the stage camel')
        self.deliver(name, w); self.save()

    # -- standard or not ----------------------------------------------------
    def mark(self, name, stage, criterion, reason, found, now_=False):
        self.s['projects'][name].setdefault('exceptions', []).append({'criterion': criterion, 'reason': reason, 'stage': stage, 'found': found, 'at': now(), **({'now': True} if now_ else {})})

    def classify(self, name, criterion, reason, now_):
        """Reported by an agent, at any stage. Nobody but a person closes it."""
        st = self.project(name)['stages']
        if criterion not in criteria.IDS: fail(f'unknown criterion: {", ".join(sorted(criteria.IDS))}')
        if len(reason.strip()) < 20 or french(reason): fail('--reason: a sentence in English that a person can decide on')
        k = next((k for k in STEPS if st.get(k) and not st[k].get('done')), None) or next((k for k in reversed(STEPS) if st.get(k)), None)
        self.mark(name, k or 'preflight', criterion, reason, 'agent', now_ or not k); self.save(); self.stamp(name, k or 'preflight'); self.show(name)

    def approve(self, name, by):
        p = self.project(name); mine = self.open(name); free = not self.active()
        if not by.strip() or by.strip() == AUTO: fail('--by: the name of the person')
        if not mine: fail(f'{name} waits for nothing: a standard project is approved automatically')
        for m in mine: m['by'], m['on'] = by, now()
        if free and self.status(name)[0] == 'to resume': self.s['current'] = name   # several accepted at once: the first goes on, the others follow
        for k, x in p['stages'].items():
            if x.get('done') and STEPS[k][2] and not x.get('by'): x['by'] = by
        if p.get('delivered') and p['stages'].get('parity', {}).get('done'): self.redeliver(name)
        self.save(); [self.stamp(name, k) for k in p['stages']]; self.show(name)

    def table(self, marks): return ['| Stage | Criterion | Why | Decision |', '|---|---|---|---|'] + [f"| {m['stage']} | {m['criterion']} | {cell(m['reason'])} | " + (f"accepted by {m['by']}" if m.get('by') else '**waiting for a person**') + ' |' for m in marks]

    def explain(self, name, f):
        """The classification of a project, at the end of its final report."""
        t = f.read_text(encoding='utf-8'); m = self.marks(name)
        if CHEAD in t: t = t[:t.index(CHEAD)] + t[t.index(CTAIL) + len(CTAIL):]
        body = ['**Non-standard.** A person decides on the points below; everything else is standard.', '', *self.table(m)] if m else ['**Standard.** No criterion of a non-standard project was met: every stage was approved automatically by its checks.']
        if not m and any(x.get('by') not in (None, AUTO) for x in self.s['projects'][name]['stages'].values()): body = ['**Standard.** No criterion of a non-standard project was met.']
        f.write_text(t.rstrip() + '\n\n' + '\n'.join([CHEAD, '## Classification', '', *body, CTAIL]) + '\n', encoding='utf-8', newline='\n')

    def summary(self):
        """output/REPORT.md: the final report of the whole folder."""
        P = self.s['projects']; out = self.root / 'output'
        if not P: return
        out.mkdir(exist_ok=True); L = ['# Migration report', '', '<!-- written by state.py: do not edit -->', '', '| Project | Class | Status | Tests on Camel | On RMIA Platform |', '|---|---|---|---|---|']
        for n in sorted(P):
            st, k = self.status(n); runs = sorted((self.root / 'work' / n).glob('runs/*-camel/result.json')); c = load_json(runs[-1])['cases'] if runs and P[n]['stages'].get('parity', {}).get('done') else None
            L.append(f"| {n} | {self.kind(n)} | {st}{': ' + k if k else ''} | " + (f"{sum(v == 'passed' for v in c.values())} of {len(c)} green" if c else '-') + f" | {'-' if self.sent(n) == 'no' else self.sent(n) + ', ' + cell(P[n]['published']['name']) + (' as ' + P[n]['published']['project'] if P[n]['published'].get('project', n) != n else '') + (', errors reported' if P[n]['published'].get('valid') is False else '')} |")
        dep = [(n, e, d) for n in sorted(P) for e, d in sorted((P[n].get('deployments') or {}).items())]
        if dep:
            L += ['', '## Deployed', '', '| Project | Environment | State when last seen | Settings without a real value | API |', '|---|---|---|---|---|']
            for n, e, d in dep: x = d.get('api') or {}; L.append(f"| {n} | {e} | {cell(d.get('state', '-'))}, {d.get('at', '')} | {', '.join(d.get('todo') or []) or 'None'} | " + (cell(f"{x.get('state')}, {x.get('access')}, accepted by {x.get('by')}" + (f", {x['url']}" if x.get('url') else '')) if x else 'not exposed') + ' |')
        odd = [n for n in sorted(P) if self.marks(n)]
        L += ['', '## Non-standard projects', ''] + (['A person decides on these points. They did not hold the other projects.', ''] if odd else ['None'])
        for n in odd: L += [f'### {n}', '', *self.table(self.marks(n)), '']
        aside = [n for n in sorted(P) if P[n].get('blocked')]
        if aside: L += ['', '## Set aside', ''] + [f"- {n}: {P[n]['blocked']}" for n in aside]
        (out / 'REPORT.md').write_text(re.sub(r'\n{3,}', '\n\n', '\n'.join(L)).rstrip() + '\n', encoding='utf-8', newline='\n')

    def block(self, name, reason):
        p = self.project(name)
        if len(reason.strip()) < 10: fail('--reason: say why, in a sentence')
        p['blocked'] = reason; self.save(); [self.stamp(name, k) for k in p['stages']]; self.show()

    def unblock(self, name):
        p = self.project(name); p.pop('blocked', None); self.save(); [self.stamp(name, k) for k in p['stages']]; self.show()


def digest(d):
    h = hashlib.sha256()
    for f in sorted(x for x in d.rglob('*') if x.is_file() and 'target' not in x.relative_to(d).parts): h.update(f.relative_to(d).as_posix().encode() + b'\0' + f.read_bytes())
    return h.hexdigest()


def main():
    a = sys.argv[1:]; opt = {}
    flag = '--now' in a; a = [x for x in a if x != '--now']
    for o in ('--root', '--by', '--reason', '--criterion'):
        if o in a:
            i = a.index(o)
            if i + 1 >= len(a): fail(f'{o} needs a value')
            opt[o] = a[i + 1]; del a[i:i + 2]
    f = Follow(Path(opt.get('--root', '.')).resolve()); c, *r = a or ['']
    if len(r) > 1 and r[1] not in STEPS: fail('unknown stage: ' + ', '.join(STEPS))
    if c == 'scan' and not r: f.scan()
    elif c in ('show', 'next') and len(r) < 2: getattr(f, c)(*r)
    elif c in ('start', 'done') and len(r) == 2: getattr(f, c)(*r)
    elif c == 'classify' and len(r) == 1 and {'--criterion', '--reason'} <= opt.keys(): f.classify(r[0], opt['--criterion'], opt['--reason'], flag)
    elif c == 'approve' and len(r) == 1 and '--by' in opt: f.approve(r[0], opt['--by'])
    elif c == 'block' and len(r) == 1 and '--reason' in opt: f.block(r[0], opt['--reason'])
    elif c in ('unblock', 'redeliver') and len(r) == 1: getattr(f, c)(r[0])
    else: fail(__doc__)


if __name__ == '__main__': main()
