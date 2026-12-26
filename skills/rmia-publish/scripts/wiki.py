#!/usr/bin/env python3
"""Write the wiki page of a finished project: what it does, how to set it up, what to know, how to follow it.

wiki.py build <project>|--all [--root <folder>]     writes work/<project>/wiki/Migration.md; contacts nobody
wiki.py push  <project>|--all [--root <folder>]     builds it, then writes it in the wiki of the project on RMIA Platform

push refuses to replace a page that somebody edited since the last time, or that this tool did not write.
Codes: 0 written or already up to date, 1 refused, 3 rmia missing, not signed in, or without the wiki commands: the page stays in work/.

The page is made from REPORT.md, the contract, application.properties and state.json. What only the lead knows goes in
work/<project>/wiki/notes.md, which is copied under "Remarks of the migration". Never edit Migration.md: it is written again.
"""
import hashlib, json, re, sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[3] / 'lib'), str(Path(__file__).resolve().parents[2] / 'migrate/scripts'), str(Path(__file__).resolve().parents[2] / 'rmia-deploy/scripts')]
from m2c import fail, french, load_yaml
from deploy import SENSITIVE, contract, variable
from publish import Away, rmia
from state import Follow, now

# title of the page: words that open the matching section of REPORT.md
REPORT = {'before': 'To read before', 'settings': 'Production settings', 'replaced': 'Work', 'differences': 'Known differences', 'unchecked': 'What the bench', 'traffic': 'Before opening'}


def sections(text):
    text = re.sub(r'<!-- classification.*?<!-- end of classification -->', '', text, flags=re.S)
    text = re.sub(r'\bYou (also )?(accepted|chose|decided|asked)\b', r'The person in charge of the migration \1\2', re.sub(r'\b([Yy])our (final )?approval\b', lambda m: ('T' if m[1] == 'Y' else 't') + f"he {m[2] or ''}approval", text))   # the reader of the wiki decided nothing
    text = re.sub(r'\bat your request\b', 'at the request of the person in charge', text)
    return {t: b.strip() for t, b in re.findall(r'^## (.+?)\n(.*?)(?=^## |\Z)', text, re.M | re.S)}


def settings(out):
    """Every setting of the application itself, with its value outside any profile. Secrets are named, never shown."""
    f = out / 'src/main/resources/application.properties'; rows = []
    for l in f.read_text(encoding='utf-8').splitlines() if f.exists() else []:
        m = re.match(r'\s*([A-Za-z][\w.-]*)\s*=\s*(.*?)\s*$', l)
        if not m or m[1].startswith(('quarkus.', 'camel.', 'log.')): continue
        must = re.fullmatch(r'\$\{([A-Z][A-Z0-9_]*)\}', m[2])
        rows.append(f"| `{must[1] if must else variable(m[1])}` | " + ('**mandatory**, a secret' if must and SENSITIVE.search(must[1]) else '**mandatory**' if must else 'a secret' if SENSITIVE.search(variable(m[1])) else f'`{m[2]}`' if m[2] else 'empty') + ' |')
    return rows


def page(follow, name):
    p = follow.project(name); out, w = follow.root / 'output' / name, follow.root / 'work' / name
    if follow.status(name)[0] != 'finished': fail(f'{name} is not finished')
    rep = sections((out / 'REPORT.md').read_text(encoding='utf-8')); part = lambda k: next((b for t, b in rep.items() if t.startswith(REPORT[k])), ''); dest = (p.get('published') or {}).get('project') or name
    ops, who = contract(follow.root, name); c = load_yaml(w / 'contract/openapi.yaml') if (w / 'contract/openapi.yaml').exists() else {}; L = [f'# {dest}', '', 'Migrated from MuleSoft to Apache Camel on Quarkus. ' + ' '.join(re.split(r'\n\s*\n', rep.get('Result', '').strip())[0].split())]
    def add(title, *body):
        body = [b for b in body if b]
        if body: L.extend(['', f'## {title}', '', '\n\n'.join(body)])
    summary = {f"{m.upper()} {p_}": (x or {}).get('summary') or '' for p_, v in (c.get('paths') or {}).items() for m, x in v.items() if isinstance(x, dict)}
    add('What it does', '| Operation | Purpose |\n|---|---|\n' + '\n'.join(f"| `{o}` | {next((s for k, s in summary.items() if o.split()[0] == k.split()[0] and o.endswith(k.split()[1])), '').replace('|', '/')} |" for o in ops) if ops else '',
        'The routes are in `src/main/resources/routes`, the transformations in `src/main/resources/mapping`. `TRACE.md` tells which route replaces each Mule flow.', *([f"The contract is in the schema registry: `{p['contract']['schema']}`, version {p['contract']['version']}."] if p.get('contract') else []))
    add('To know before production', part('before'), *(f"The application believes what the caller writes in `{h}`. An API key or a token does not prevent it, so the gateway must set this header itself." for h, _ in who))
    rows = settings(out)
    add('Set it up', part('settings'), '### On RMIA Platform', 'The settings are environment variables of the integration. In the console they are the capacity `c-environment`. With the CLI:',
        f"```bash\nrmia integration capacity set {dest} c-environment --file settings.json   # replaces the whole list\nrmia integration apply {dest} --wait 15m\n```", 'where `settings.json` holds `{"vars": ["NAME=value", "SECRET=secret:<configuration>/<key>"]}`. The first setting is always `QUARKUS_HTTP_PORT=8080`, the port on which the platform calls the application. A secret comes from a configuration of Secret Manager made available in the environment.',
        '### Every setting of the application', 'Values outside any profile. An environment variable replaces them.\n\n| Variable | Value |\n|---|---|\n' + '\n'.join(rows) if rows else '')
    dep = p.get('deployments') or {}
    if dep: add('Where it runs', '| Environment | Last seen | Settings without a real value | API |\n|---|---|---|---|\n' + '\n'.join(f"| {e} | {d.get('state', '-')}, {d.get('at', '')} | {', '.join(f'`{x}`' for x in d.get('todo') or []) or 'none'} | {((d.get('api') or {}).get('state', '') + ' ' + (d.get('api') or {}).get('url', '')).strip() or 'not exposed'} |" for e, d in sorted(dep.items())))
    add('Follow it', f"| Question | Command |\n|---|---|\n| Is it well? | `rmia integration health {dest}` |\n| Which errors, how often? | `rmia integration errors {dest} --since 1h` |\n| What happened around that time? | `rmia integration logs {dest} --around <time>` |\n| Which routes received messages? | `rmia integration routes {dest}` |\n| Where did a call spend its time? | `rmia integration traces {dest} --errors`, then `rmia trace show <trace>` |\n| Why did the build fail? | `rmia build logs {dest} --contains ERROR` |\n| Go back | `rmia integration rollback {dest} <revision>` |", 'Add `--env <environment>` to each. Every log line of a call carries its correlation identifier.')
    add('Before opening the traffic', part('traffic')); add('Differences with Mule', part('differences')); add('What was replaced', part('replaced')); add('What was not checked', part('unchecked'))
    notes = w / 'wiki/notes.md'; add('Remarks of the migration', notes.read_text(encoding='utf-8').strip() if notes.exists() else '')
    add('Change it', 'The acceptance tests were frozen on Mule and passed on this code. They stay with the migration team, so tell them before changing a behaviour. After a change, `rmia project push`, then `rmia integration apply`.', 'This page is written by the migration tool, which refuses to replace it once somebody has edited it.')
    return '\n'.join(L) + '\n'


def build(follow, name):
    t = page(follow, name)
    if french(t): fail(f'{name}: the page is not in English')
    if re.search(r'PRIVATE KEY-----', t): fail(f'{name}: the page holds a private key')
    f = follow.root / 'work' / name / 'wiki/Migration.md'; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t, encoding='utf-8', newline='\n'); return f


def push(follow, name):
    f = build(follow, name); p = follow.s['projects'][name]; pub = p.get('published') or {}
    if not pub.get('at'): print(f'{name}: page not sent, the project is not on the platform yet: publish.py push'); return 1
    if rmia('project', 'wiki', 'write', '--help', soft=True).stdout.find('--if-revision') < 0: raise Away('this rmia has no command for the wiki, version 0.22.1 or later is needed')
    to = (pub['project'], 'Migration'); bu = ('--business-unit', pub['unit'], '-o', 'json'); sha = lambda t: hashlib.sha256(t.replace('\r\n', '\n').strip().encode()).hexdigest(); text = f.read_text(encoding='utf-8')
    pages = json.loads(rmia('project', 'wiki', 'list', pub['project'], *bu).stdout or '[]'); there = json.loads(rmia('project', 'wiki', 'read', *to, *bu).stdout) if '"Migration"' in json.dumps(pages) else None; old = p.get('wiki') or {}
    if there and sha(there['content']) == sha(text): print(f'{name}: page already up to date')
    else:
        if there and sha(there['content']) != old.get('content'): print(f'{name}: page not sent\n- the page Migration of {pub["project"]} was written or edited by somebody else: carry their changes into work/{name}/wiki/notes.md, then ask before replacing it'); return 1
        rmia('project', 'wiki', 'write', *to, '--file', f, '-m', 'Page of the migration', *(['--if-revision', there['revision']] if there else []), *bu)
        if sha(json.loads(rmia('project', 'wiki', 'read', *to, *bu).stdout)['content']) != sha(text): print(f'{name}: page sent, but the platform gives back another content'); return 1
        print(f'{name}: page Migration written in the wiki of {pub["project"]}, read back identical')
    p['wiki'] = {'content': sha(text), 'at': now()}; follow.save(); return 0


def main():
    a = sys.argv[1:]
    if {'-h', '--help'} & set(a): print(__doc__); return
    root = '.'
    if '--root' in a: i = a.index('--root'); root = (a[i + 1:i + 2] or [fail('--root needs a value')])[0]; del a[i:i + 2]
    if len(a) != 2 or a[0] not in ('build', 'push'): fail(__doc__)
    worst = 0; follow = Follow(Path(root).resolve())
    for n in [n for n in sorted(follow.s['projects']) if follow.status(n)[0] == 'finished'] if a[1] == '--all' else a[1:]:
        if a[0] == 'build': print(build(follow, n).relative_to(follow.root).as_posix()); continue
        try: worst = max(worst, push(follow, n))
        except Away as e: print(f'{n}: page not sent, {e}. It is in work/{n}/wiki/Migration.md'); sys.exit(3)
    sys.exit(worst)


if __name__ == '__main__': main()
