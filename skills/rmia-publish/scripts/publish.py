#!/usr/bin/env python3
"""Send delivered projects to RMIA Platform with the rmia CLI. Sends the source only: deploys nothing.

Run it in the workspace, the folder that holds output/ and state.json (or give --root <folder>).

publish.py check <project>|--all     what would keep a project from being sent; contacts nobody
publish.py push  <project>|--all     create the project on the platform, send output/<project>, read it back, have it validated
     --business-unit <id>            default: the one of the last publication, else the one of rmia set-bu
     --dry-run                       say what push would do, change nothing

Sent only when everything is right: migration finished, non-standard points accepted, tests still frozen, every case
green on Camel, delivery unchanged, no secret in it. --all takes the finished projects not yet sent in their present state.

Codes: 0 sent (or nothing to send), 1 refused, 2 sent but the platform reports an error, 3 rmia missing or not signed in.
"""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[3] / 'lib'), str(Path(__file__).resolve().parents[2] / 'migrate/scripts')]
import host
from m2c import PLUGIN, load_json, fail
from state import Follow, digest, now

SECRET = re.compile(r'^\s*([\w.%"-]*(?:secret|password|passwd|token|api-?key|private-?key)[\w."-]*)\s*[=:]\s*(\S.*)$', re.I)
KEYS = {'.jks', '.p12', '.pfx', '.pem', '.key', '.keystore'}


class Away(Exception): """rmia is missing, not signed in, or does not answer: a matter for the person, not for the project."""


def rmia(*args, soft=False):
    exe = host.find_rmia()
    if not exe: raise Away('rmia is not installed: run bench.py setup')
    r = subprocess.run([*([sys.executable] if str(exe).endswith('.py') else []), str(exe), *map(str, args)], capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
    if r.returncode and re.search(r'rmia login|session has expired|not signed in', r.stdout + r.stderr): raise Away('not signed in to RMIA Platform: run rmia login (rmia login --no-browser on a server)')
    if r.returncode and not soft: fail(f"rmia {' '.join(map(str, args[:2]))}: {(r.stderr or r.stdout).strip()[-600:]}")
    return r


def files(d): return {f.relative_to(d).as_posix(): f.read_bytes().replace(b'\r\n', b'\n') for f in sorted(d.rglob('*')) if f.is_file() and not {'target', '.git'} & set(f.relative_to(d).parts)}


def names(x):
    """The project names in the JSON answer of the platform, whatever wraps the list."""
    if isinstance(x, list): return {i['name'] for i in x if isinstance(i, dict) and isinstance(i.get('name'), str)} or set().union(*map(names, x), set())
    return set().union(*map(names, x.values()), set()) if isinstance(x, dict) else set()


def problems(follow, name):
    """What the machine can check without the platform."""
    p = follow.project(name); st, k = follow.status(name); out, w = follow.root / 'output' / name, follow.root / 'work' / name
    if st != 'finished': return [f'not finished: {st}' + (f' ({k})' if k else '')]
    if not out.is_dir(): return [f'output/{name} is missing']
    bad = [] if digest(out) == p.get('delivered') else [f'output/{name} was changed since the delivery']
    r = subprocess.run([sys.executable, '-X', 'utf8', str(PLUGIN / 'skills/baseline-freeze/scripts/freeze.py'), 'verify', str(w)], capture_output=True, text=True, encoding='utf-8')
    if r.returncode: bad.append('the frozen tests changed: freeze.py verify')
    runs = sorted(w.glob('runs/*-camel/result.json')); cases = load_json(runs[-1])['cases'] if runs else {}; red = [c for c, v in cases.items() if v != 'passed']
    if not cases or red: bad.append(f"red on Camel: {', '.join(red)}" if red else 'no test result on Camel')
    for f in (x for x in out.rglob('*') if x.is_file()):
        rel = f.relative_to(out).as_posix()
        if f.suffix in KEYS or f.name == '.env': bad.append(f'{rel}: a key or secret file does not go to the platform')
        elif f.suffix in ('.properties', '.yaml', '.yml', '.json', '.xml'):
            t = f.read_text(encoding='utf-8', errors='replace')
            if 'PRIVATE KEY-----' in t: bad.append(f'{rel}: holds a private key')
            if f.suffix == '.properties': bad += [f'{rel}:{i}: {m[1]} has a value in clear' for i, l in enumerate(t.splitlines(), 1) if (m := SECRET.match(l)) and '${' not in m[2] and m[2].lower() not in ('true', 'false')]
    return bad


def unit(follow, name, given):
    """Business unit to send to: a project already sent stays where it is."""
    c = json.loads(rmia('config', 'show').stdout or '{}'); known = {b['id']: b['name'] for b in c.get('businessUnits') or []}; cur = c.get('businessUnit') or {}
    i = given or follow.s['projects'][name].get('published', {}).get('unit') or cur.get('id')
    if not i: raise Away('no business unit chosen: run rmia set-bu')
    return i, known.get(i) or (cur.get('name') if i == cur.get('id') else None) or i


def push(follow, name, given, dry):
    bad = problems(follow, name)
    if bad: print(f'{name}: not sent'); [print(f'- {b}') for b in bad]; return 1
    p = follow.s['projects'][name]; out = follow.root / 'output' / name; i, label = unit(follow, name, given); bu = ('--business-unit', i); pub = p.get('published') or {}; mine = pub.get('unit') == i
    there = name in names(json.loads(rmia('project', 'list', *bu, '-o', 'json').stdout or '[]')); cases = len(load_json(sorted((follow.root / 'work' / name).glob('runs/*-camel/result.json'))[-1])['cases'])
    with tempfile.TemporaryDirectory(prefix='m2c-rmia-') as tmp:
        tmp = Path(tmp); here = tmp / name; shutil.copytree(out, here, ignore=shutil.ignore_patterns('target', '.git')); want = files(here)   # a copy: rmia may write in the folder it sends
        def fetch(to): rmia('project', 'fetch', name, *bu, '--dir', tmp / to); return files(tmp / to)
        if there:
            seen = fetch('before'); same = seen == want
            if not mine and not same: print(f'{name}: not sent\n- business unit {label} already has a project of this name, which this tool did not send: rename or remove one of them'); return 1
            if mine and pub.get('content') and seen != want and digest(tmp / 'before') != pub['content']: print(f'{name}: not sent\n- it was changed on the platform since the last time: carry these changes over first'); return 1
        else: same = False
        if dry: print(f"{name}: {'nothing to send' if same else 'would be ' + ('updated' if there else 'created')} in business unit {label}, {len(want)} files"); return 0
        if not there:
            rmia('project', 'create', name, *bu, '--no-fetch', '--description', 'Migrated from MuleSoft to Apache Camel')
            p['published'] = {'unit': i, 'name': label, 'created': now()}; follow.save()   # an interruption after this line is resumed by the next push
        if not same: print(rmia('project', 'push', here, '--project', name, *bu, '--delete', '-m', f'Migrated from MuleSoft: {cases} of {cases} frozen tests green on Camel').stdout.strip())
        got = fetch('after'); diff = sorted(k for k in got.keys() | want.keys() if got.get(k) != want.get(k))
        if diff: print(f"{name}: sent, but the platform does not hold the same files: {', '.join(diff[:8])}"); return 1
        v = rmia('project', 'validate', name, *bu, '-o', 'json', soft=True); text = v.stdout.strip()
        try: valid = json.loads(text).get('valid')
        except (ValueError, AttributeError): valid = None
        p['published'] = {'unit': i, 'name': label, 'at': now(), 'delivery': p['delivered'], 'content': digest(tmp / 'after'), 'valid': valid}; follow.save()
    print(f'{name}: sent to business unit {label}, {len(want)} files read back identical; ' + ('validated by the platform' if valid else 'THE PLATFORM REPORTS ERRORS:\n' + text[:3000] if valid is False else 'not validated, this rmia cannot do it: ' + (v.stderr.strip().splitlines() or ['no answer'])[0][:200]))
    return 2 if valid is False else 0


def main():
    a = sys.argv[1:]; opt = {}; dry, every = '--dry-run' in a, '--all' in a; a = [x for x in a if x not in ('--dry-run', '--all')]
    for o in ('--root', '--business-unit'):
        if o in a:
            k = a.index(o)
            if k + 1 >= len(a): fail(f'{o} needs a value')
            opt[o] = a[k + 1]; del a[k:k + 2]
    if a[:1] not in (['check'], ['push']) or len(a) != (1 if every else 2): fail(__doc__)
    follow = Follow(Path(opt.get('--root', '.')).resolve()); P = follow.s['projects']; todo = a[1:] or [n for n in sorted(P) if follow.status(n)[0] == 'finished' and (a[0] == 'check' or follow.sent(n) != 'yes')]; worst = 0
    if not todo: print('nothing to send')
    for n in todo:
        if a[0] == 'check':
            bad = problems(follow, n); print(f"{n}: {'ready to send' if not bad else 'not ready'}"); [print(f'- {b}') for b in bad]; worst = max(worst, bool(bad)); continue
        try: worst = max(worst, push(follow, n, opt.get('--business-unit'), dry))
        except Away as e: print(f'{n}: not sent, {e}'); sys.exit(3)
    sys.exit(int(worst))


if __name__ == '__main__': main()
