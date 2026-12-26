#!/usr/bin/env python3
"""Deploy projects sent to RMIA Platform, watch them, and publish them on a gateway once a person agreed.

Run it in the workspace, the folder that holds output/ and state.json (or give --root <folder>).

deploy.py plan   <project> --env <e> [--set NAME=value]...   settings it has, lacks, or leaves on an address of the bench; changes nothing
deploy.py deploy <project> --env <e> [--set NAME=value]... [--ref <branch or tag>] [--wait 15m] [--rebuild] [--approved-by <person>]
     creates the integration if needed, writes its settings, applies, and gives the cause when it does not start.
     --rebuild takes it down first; --approved-by is required in a production environment
deploy.py watch  <project> --env <e> [--for 5m]              state, restarts and new errors, until the time is up; several can run at once
deploy.py expose <project> --env <e> --gateway <g> --access-point <a> --access open|protected
     shows what would be published, and a code. Changes nothing.
     ... --plan <code> --approved-by <person>                does it. open: published at once. protected: created without being published
     ... --rule-ready                                        protected, once the person added the rule: publishes, checks that a call without credentials is refused
deploy.py unexpose <project> --env <e> --yes                 takes the API off the gateway, keeps its settings

--business-unit <id>: default, the one the project was sent to. Values of --set: NAME=value or NAME=secret:<configuration>/<key>.
deploy, watch, expose with --plan and unexpose write what they did in state.json and output/REPORT.md.
Codes: 0 done (plan shown, or running well), 1 refused, 2 something is wrong on the platform, 3 rmia missing or not signed in.
"""
import contextlib, hashlib, json, os, re, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[3] / 'lib'), str(Path(__file__).resolve().parents[2] / 'migrate/scripts'), str(Path(__file__).resolve().parents[2] / 'rmia-publish/scripts')]
from m2c import fail, load_yaml
from publish import Away, rmia
from state import Follow, now

SENSITIVE = re.compile(r'SECRET|PASSWORD|PASSWD|TOKEN|KEY$|CREDENTIAL', re.I)
DUMMY = 'dev-placeholder'      # the only value a secret may have in clear, and never in production
STEP = float(os.environ.get('M2C_WATCH_STEP', 30))
# headers by which a caller says who it is: whoever writes them is believed, unless the gateway sets them itself
IDENTITY = re.compile(r'(user|student|customer|client|account|tenant|member|subject|patient|employee|owner|partner)s?-?(id|name|key)?$|role|scope|^x-auth', re.I)
TRUSTED = re.compile(r'gateway|token|authenti|identit|autenticad', re.I)
variable = lambda key: re.sub(r'[^A-Za-z0-9]', '_', key).upper()


def seconds(t):
    m = re.fullmatch(r'(\d+)([smh])', t) or fail(f'{t}: write a duration such as 90s, 10m or 1h'); return int(m[1]) * {'s': 1, 'm': 60, 'h': 3600}[m[2]]


def needs(out, given):
    """What the delivered properties leave to the environment: ({mandatory variable: property}, {variable: address of the bench})."""
    f = out / 'src/main/resources/application.properties'; props, prof = {}, given.get('QUARKUS_PROFILE', 'prod')
    lines = [m.groups() for l in (f.read_text(encoding='utf-8').splitlines() if f.exists() else []) if (m := re.match(r'\s*([%\w."-][^=:\s]*)\s*[=:]\s*(.*?)\s*$', l)) and not l.lstrip().startswith(('#', '!'))]
    for k, v in lines:
        if not k.startswith('%'): props[k] = v
    for k, v in lines:
        if k.startswith(f'%{prof}.'): props[k[len(prof) + 2:]] = v
    must, bench = {}, {}
    for k, v in props.items():
        if variable(k) in given: continue
        for x in re.findall(r'\$\{([A-Z][A-Z0-9_]*)\}', v):
            if x not in given: must[x] = k
        if re.search(r'\blocalhost\b|\b127\.0\.0\.1\b|\.example\.(com|org|net)\b', v): bench[variable(k)] = v
    return must, bench


class Place:
    """One project in one environment."""
    def __init__(self, follow, name, env, unit=None):
        p = follow.project(name); pub = p.get('published') or {}
        if not pub.get('at'): fail(f'{name} was not sent to RMIA Platform yet: publish.py push {name}')
        self.follow, self.project, self.name, self.p, self.unit = follow, name, pub.get('project', name), p, unit or pub['unit']
        if self.unit != pub['unit']: fail(f"{name} was sent to business unit {pub['name']}: deploy it from there")
        envs = self.ask('env', 'list', env=False); envs = envs if isinstance(envs, list) else envs.get('environments') or envs.get('items') or []
        e = next((e for e in envs if env in (e['name'], e.get('alias'))), None) or fail(f"no environment {env} in this business unit: {', '.join(e.get('alias') or e['name'] for e in envs)}")
        self.env, self.id, self.type = e.get('alias') or e['name'], e['name'], e.get('type', '')

    @property
    def record(self): return self.p.setdefault('deployments', {}).setdefault(self.env, {})

    def run(self, *a, env=True, soft=False): return rmia(*a, '--business-unit', self.unit, *(('--env', self.id) if env else ()), soft=soft)

    def ask(self, *a, env=True, soft=False):
        r = self.run(*a, '-o', 'json', env=env, soft=soft)
        try: return json.loads(r.stdout or '{}')
        except ValueError: return {} if soft else fail(f"rmia {' '.join(a[:3])}: unreadable answer: {r.stdout[:200]}")

    def exists(self, *kind):
        """Is there an object of that kind with the name of this project?"""
        return any(c['name'] == self.name for app in self.ask(*kind, 'list').get('applications') or [] for c in app.get('components', []))

    def status(self): return self.ask('integration', 'status', self.name, soft=True)

    def ours(self, st):
        """An integration of that name may belong to somebody else: ours runs the project we sent."""
        url = ((st.get('details') or {}).get('source') or {}).get('url') or ''
        return url.endswith(f'/{self.unit}/{self.name}.git') if url else bool(self.record.get('created'))

    def with_file(self, settings, *a):
        """Settings travel in a file: a command line can be read by the other programs of the machine."""
        with tempfile.TemporaryDirectory(prefix='m2c-deploy-') as tmp:
            f = Path(tmp) / 'settings.json'; f.write_text(json.dumps(settings), encoding='utf-8'); return self.run(*a, '--file', f)

    def save(self, **k):
        """Adds to the state as it is now on disk: a command that lasted minutes must not write back what it read at its start."""
        with alone(self.follow.root / 'state.lock'):
            self.follow = Follow(self.follow.root); self.p = self.follow.project(self.project); self.record.update(k, at=now()); self.follow.save()


@contextlib.contextmanager
def alone(lock):
    for _ in range(300):
        try: os.close(os.open(lock, os.O_CREAT | os.O_EXCL)); break
        except (FileExistsError, PermissionError):
            with contextlib.suppress(OSError):
                if time.time() - lock.stat().st_mtime > 60: lock.unlink()   # left by a command that was stopped
            time.sleep(0.1)
    else: fail(f'{lock} is held by another command')
    try: yield
    finally: lock.unlink(missing_ok=True)


def settings(pl, there, sets):
    """Settings of the environment with those given on top. The platform replaces the whole list, so the present ones are read first."""
    cur = (pl.ask('integration', 'capacity', 'list', pl.name, '--capacity', 'c-environment').get('settings') or {}) if there else {}
    v = {'QUARKUS_HTTP_PORT': '8080', **dict(x.split('=', 1) for x in cur.get('vars') or [])}
    for s in sets:
        if not re.match(r'[A-Za-z_]\w*=', s): fail(f'--set {s.split("=")[0]}: write NAME=value')
        k, x = s.split('=', 1); v[k] = x
    for k, x in v.items():
        if SENSITIVE.search(k) and not x.startswith('secret:') and (x != DUMMY or pl.type == 'production'): fail(f'{k}: a secret is not given in clear. Create it with rmia secret create and distribute it, then --set {k}=secret:<configuration>/<key>' + ('' if pl.type == 'production' else f'. For a trial without the real one: {k}={DUMMY}'))
    return cur, v


def unreal(pl):
    """Settings of the running integration that have no real value."""
    v = settings(pl, True, [])[1]; return [*needs(pl.follow.root / 'output' / pl.project, v)[1], *(k for k, x in v.items() if x == DUMMY)]


def show(pl, v):
    must, bench = needs(pl.follow.root / 'output' / pl.project, v); dummy = [k for k, x in v.items() if x == DUMMY]
    print(f'{pl.project}: integration {pl.name}, environment {pl.env} ({pl.type})')
    for k, x in v.items(): print(f"  {k} = {'(dummy value)' if x == DUMMY else x}")
    for k, p in must.items(): print(f'- MISSING {k} ({p}): the application does not start without it')
    for k, x in bench.items(): print(f'- {k} is still {x}, an address of the bench or an example: the calls it serves will fail')
    if dummy: print(f"- dummy value for {', '.join(dummy)}: the system behind will refuse the calls")
    return must, bench, dummy


def explain(pl):
    """Why it does not run: the problems of the platform, then the build, then the application."""
    st = pl.status(); s = st.get('state') or {}; print(f"{pl.name}: {s.get('label', 'unknown')}, {s.get('detail', '')}")
    for x in st.get('problems') or []: print('- ' + (x if isinstance(x, str) else json.dumps(x, ensure_ascii=False))[:400])
    b = [l for l in pl.run('build', 'logs', pl.name, '--contains', 'ERROR', '--tail', 60, soft=True).stdout.splitlines() if 'ERROR' in l]
    if b: print('Build:'); [print('  ' + l[:300]) for l in b[:12]]
    for g in (pl.ask('integration', 'errors', pl.name, '--since', '15m', soft=True).get('groups') or [])[:8]: print(f"  {g.get('count')} x {g.get('logger')}: {g.get('message', '')[:300]}")


def deploy(pl, opt, sets, rebuild):
    if pl.follow.sent(pl.project) != 'yes': fail(f'{pl.project}: the platform holds an older version: publish.py push {pl.project}')
    if pl.type == 'production' and not opt.get('--approved-by'): fail(f'{pl.env} is a production environment: a person must agree to this deployment. Then --approved-by <person>')
    there = pl.exists('integration'); st = pl.status() if there else {}
    if there and not pl.ours(st): fail(f'{pl.env} already has an integration {pl.name} that does not run this project: it is left untouched. Ask the person')
    cur, v = settings(pl, there, sets); must, bench, dummy = show(pl, v)
    if must: fail('mandatory settings are missing')
    head = ((pl.ask('project', 'history', pl.name, env=False).get('commits') or [{}])[0]).get('commit'); ref = opt.get('--ref')
    if not there:
        pl.run('integration', 'create', pl.name, '--project', pl.name, *(('--ref', ref) if ref else ()), '--description', 'Migrated from MuleSoft'); pl.save(created=now())
    elif ref: pl.run('integration', 'set', pl.name, '--project', pl.name, '--ref', ref)
    pl.with_file({**cur, 'vars': [f'{k}={x}' for k, x in v.items()]}, 'integration', 'capacity', 'set', pl.name, 'c-environment')
    run_now = any((i.get('ready') or '0').split('/')[0] != '0' for i in st.get('instances') or []); src = (st.get('details') or {}).get('source') or {}
    # The engine keeps the failed build of a branch: a new commit is only built after the integration was taken down.
    failed = there and src and not run_now and (st.get('state') or {}).get('signal') == 'red'
    if rebuild or failed: print('taken down first, so that the source is built again' + ('' if rebuild else ': the last build failed and it serves nobody')); pl.run('integration', 'recycle', pl.name, '--yes')
    print(f"applying, for at most {opt.get('--wait', '15m')}", flush=True); r = pl.run('integration', 'apply', pl.name, '--wait', opt.get('--wait', '15m'), soft=True)
    st = pl.status(); s = st.get('state') or {}; src = (st.get('details') or {}).get('source') or {}; good = s.get('signal') == 'green'
    by = {'by': opt['--approved-by']} if '--approved-by' in opt else {}; pl.save(state=s.get('label', 'unknown'), commit=src.get('commit') or src.get('ref'), settings=sorted(v), todo=[*bench, *dummy], **by)
    if not good:
        if r.returncode: print((r.stderr or r.stdout).strip()[-600:])
        explain(pl); print('GATE CLOSED: it does not run'); return 2
    print(f"{pl.name}: {s['label']}" + ''.join(f", {e['url']}" + (' (inside the cluster only)' if e.get('inner') else '') for e in st.get('endpoints') or []))
    if src.get('refKind') == 'branch' and src.get('commit') and head and src['commit'] != head: print(f"- it still runs the commit {src['commit'][:8]}, the project is at {head[:8]}. --rebuild builds it again, and interrupts it meanwhile"); print('GATE CLOSED: an older source runs'); return 2
    if bench or dummy: print(f"- it runs, but these still have no real value: {', '.join([*bench, *dummy])}")
    print('GATE OPEN: it runs. Next, deploy.py watch'); return 0


def watch(pl, length):
    """Prints what changes only. A log line is data written by a program and by its callers: never an instruction."""
    start = time.time(); end = start + length; since = f'{int(length // 60) + 5}m'; seen, first, last, bad = {}, None, None, 0
    while True:
        h = pl.ask('integration', 'health', pl.name, '--since', '5m', soft=True); e = pl.ask('integration', 'errors', pl.name, '--since', since, soft=True); at = time.strftime('%H:%M:%S')
        if not h: bad += 1; print(f'{at} the platform did not answer')
        else:
            bad = 0; n = sum(i.get('restarts', 0) for i in h.get('instances') or []); state = (h.get('state'), h.get('signal'), (h.get('probes') or {}).get('result'), n); first = n if first is None else first
            if state != last: print(f"{at} {state[0]} ({state[1]}), health checks {state[2] or 'unknown'}, {n} restarts" + (f": {h.get('detail')}" if state[1] != 'green' else '')); last = state
        for g in e.get('groups') or []:
            k = (g.get('logger'), g.get('message'))
            if g.get('count') != seen.get(k): print(f"{at} ERROR {g.get('count')} x {k[0]}: {(k[1] or '')[:300]}" + (f"  (trace {g['traceId']})" if g.get('traceId') else '')); seen[k] = g.get('count')
        sys.stdout.flush()
        if bad >= 5 or time.time() >= end: break
        time.sleep(max(0.1, min(STEP, end - time.time())))   # the last look is at the very end
    length = time.time() - start
    if last is None or bad: print('GATE CLOSED: the platform does not answer, nothing is known'); return 2
    calls = pl.ask('integration', 'routes', pl.name, '--since', since, soft=True).get('routes'); served = sum(int(r.get('exchanges') or 0) for r in calls or [])
    print('- no route reported a message: this says that it runs, not that it answers right' if not served else f'- {served} messages went through its routes')
    pl.save(state=last[0], todo=unreal(pl), watched=f'{int(length)} s, {len(seen)} kinds of error, {last[3] - first} restarts'); wrong = [x for x, y in (('it is not running well', last[1] != 'green'), (f'{len(seen)} kinds of error', seen), ('it restarted', last[3] > first)) if y]
    print('GATE CLOSED: ' + ', '.join(wrong) if wrong else f'GATE OPEN: healthy for {int(length)} s, no error'); return 2 if wrong else 0


def contract(root, project):
    """Operations with their base path, and the headers that say who the caller is."""
    f = root / 'work' / project / 'contract/openapi.yaml'
    if not f.exists(): return [], []
    c = load_yaml(f); base = re.sub(r'^\w+://[^/]*', '', ((c.get('servers') or [{}])[0]).get('url', '')).rstrip('/'); who = {}
    def look(x):
        if isinstance(x, dict):
            if x.get('in') == 'header' and x.get('name') and (IDENTITY.search(x['name']) or TRUSTED.search(x.get('description') or '')): who[x['name']] = x.get('description') or ''
            x = list(x.values())
        if isinstance(x, list): [look(y) for y in x]
    look(c); return [f'{m.upper()} {base}{p}' for p, x in (c.get('paths') or {}).items() for m in x if m in ('get', 'post', 'put', 'patch', 'delete', 'head', 'options')], sorted(who.items())


def call(url):
    """Answer to a call without credentials, on a path no application has: it can change nothing there."""
    class Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a): return None
    try: return urllib.request.build_opener(Stay).open(url.rstrip('/') + '/m2c-exposure-check', timeout=20).status
    except urllib.error.HTTPError as e: return e.code
    except (OSError, ValueError): return None


def answer(url):
    for _ in range(5):
        c = call(url)
        if c not in (None, 502, 503): return c
        time.sleep(min(STEP, 5))
    return c


def expose(pl, opt, ready):
    g, ap, access = (opt.get(o) or fail(f'expose needs {o}') for o in ('--gateway', '--access-point', '--access'))
    if access not in ('open', 'protected'): fail('--access: open or protected')
    st = pl.status()
    if not pl.ours(st) or (st.get('state') or {}).get('signal') != 'green': fail(f'{pl.name} does not run in {pl.env}: deploy it first')
    gw = pl.ask('api', 'gateway', 'status', g); ls = pl.ask('api', 'gateway', 'listener', 'list', gw['component'])['listeners']
    l = next((x for x in ls if x['settings']['name'] == ap), None) or fail(f"gateway {g} has no access point {ap}: {', '.join(x['settings']['name'] for x in ls)}"); s = l['settings']
    if s['protocol'] not in ('HTTPS', 'HTTP'): fail(f"access point {ap} is {s['protocol']}: an HTTP application needs HTTPS or HTTP")
    where = gw['details'].get('exposure', 'unknown'); host = s.get('hostname') or ''; scheme = s['protocol'].lower()
    url = f'{scheme}://{pl.name}-{pl.env}{host[1:]}' if host.startswith('*.') else f'{scheme}://{host}/{pl.env}/{pl.name}' if host else f'{scheme}://<gateway>/<business unit>/{pl.env}/{pl.name}'
    port = 80; ops, who = contract(pl.follow.root, pl.project); mine = pl.record.get('api') or {}; there = pl.exists('api', 'instance')
    if there and not mine: fail(f'{pl.env} already has an API {pl.name} that this tool did not create: it is left untouched. Ask the person')
    code = hashlib.sha256(json.dumps([pl.unit, pl.id, pl.name, gw['component'], s, where, access, ops, who], sort_keys=True).encode()).hexdigest()[:8]
    print(f"API {pl.name}, environment {pl.env} ({pl.type})\n  address       {url}\n  gateway       {gw.get('alias') or g}, access point {ap}, {s['protocol']} port {s['port']}\n  reachable by  " + ('ANYONE ON THE INTERNET' if where == 'public' else f'what can reach a gateway that is {where}'))
    print('  protection    ' + ('NONE: every caller is served, without identifying itself' if access == 'open' else 'a rule that a person adds in the console before anything is published'))
    if scheme == 'http': print('  transport     IN CLEAR: calls and answers can be read on the way')
    writes = [o for o in ops if o.split()[0] not in ('GET', 'HEAD', 'OPTIONS')]; print(f"  operations    {', '.join(ops) or 'unknown, no contract found'}" + (f"\n  of which {len(writes)} can change data" if writes else ''))
    for h, d in who: print(f"  IDENTITY      {h}{': ' + d if d else ''}\n                the application believes what the caller writes there. An API key or a token does not prevent it: the gateway must set this header itself")
    todo = unreal(pl)
    if todo: print(f"  not ready     {', '.join(todo)} still have no real value")
    if opt.get('--plan') != code or not opt.get('--approved-by'):
        if '--plan' in opt and opt['--plan'] != code: print(f'- the code {opt["--plan"]} was given for something else: have the person look at this plan')
        print(f'  code          {code}\nnothing was changed. Show this plan to the person; if they agree: --plan {code} --approved-by <person>'); return 1 if '--plan' in opt else 0
    if not there:
        pl.with_file({'gateway': l['gateway'], 'backend': {'name': pl.name, 'appName': st.get('application'), 'kind': 'Service', 'port': port}}, 'api', 'instance', 'create', pl.name, '--description', 'Migrated from MuleSoft')
    pl.save(api={**mine, 'created': mine.get('created') or now(), 'access': access, 'by': opt['--approved-by'], 'plan': code, 'state': mine.get('state', 'created, not published')})
    if access == 'protected' and not ready:
        print(f'{pl.name}: created, NOT published. In the console: API Manager, API Instances, {pl.name}, Security policies. Add the rule API keys or token verification (JWT), without deploying. Then the same command with --rule-ready'); return 0
    r = pl.run('api', 'instance', 'apply', pl.name, '--wait', opt.get('--wait', '5m'), soft=True); a = pl.ask('api', 'instance', 'status', pl.name, soft=True); url = (a.get('details') or {}).get('url') or url; good = (a.get('state') or {}).get('signal') == 'green'; c = answer(url) if good else None
    if access == 'protected' and c in (None, 502, 503) and good and (where != 'public' or mine.get('state') == 'published'):   # out of reach from here, or already published: nothing shows that it is open
        pl.save(api={**pl.record['api'], 'state': 'published, protection not proved', 'url': url}); print(f'GATE CLOSED: published at {url}, which does not answer from this machine: have a call without credentials tried from inside'); return 2
    if access == 'protected' and c not in (401, 403):   # better no API than one that serves everybody while a person believes it is protected
        pl.run('api', 'instance', 'recycle', pl.name, '--yes'); pl.save(api={**pl.record['api'], 'state': 'withdrawn'})
        print(f"GATE CLOSED: withdrawn at once. A call without credentials got {c or 'no answer'} instead of 401 or 403, so the protection is not proved" + ('' if good else f": {(a.get('state') or {}).get('detail') or (r.stderr or r.stdout).strip()[-300:]}")); return 2
    pl.save(api={**pl.record['api'], 'state': 'published' if good else 'not running', 'url': url})
    if not good: print(f"GATE CLOSED: {(a.get('state') or {}).get('detail') or (r.stderr or r.stdout).strip()[-300:]}. deploy.py unexpose withdraws it"); return 2
    if c in (None, 502, 503): print(f"GATE CLOSED: published at {url}, but {'nothing answers from this machine' if c is None else f'the gateway answers {c}'}"); return 2
    print(f'GATE OPEN: published at {url}. A call without credentials ' + ('is refused' if c in (401, 403) else 'reaches the application') + f' ({c})'); return 0


def unexpose(pl, yes):
    mine = pl.record.get('api') or fail(f'this tool published no API {pl.name} in {pl.env}')
    if not yes: fail(f"{mine.get('url', pl.name)} would stop answering: ask the person, then --yes")
    pl.run('api', 'instance', 'recycle', pl.name, '--yes'); pl.save(api={**mine, 'state': 'withdrawn'}); print(f'{pl.name}: withdrawn from the gateway, its settings are kept'); return 0


def main():
    if {'-h', '--help'} & set(sys.argv): print(__doc__); return
    a = sys.argv[1:]; opt, sets = {}, []; flags = {f for f in ('--rebuild', '--rule-ready', '--yes') if f in a}; a = [x for x in a if x not in flags]; keep = []
    while a:
        x = a.pop(0)
        if x == '--set' and a: sets.append(a.pop(0))
        elif x in ('--env', '--root', '--business-unit', '--ref', '--wait', '--for', '--gateway', '--access-point', '--access', '--plan', '--approved-by') and a: opt[x] = a.pop(0)
        else: keep.append(x)
    if len(keep) != 2 or keep[0] not in ('plan', 'deploy', 'watch', 'expose', 'unexpose') or '--env' not in opt: fail(__doc__)
    if not opt.get('--approved-by', 'x').strip(): fail('--approved-by: the name of the person who agreed')
    try:
        pl = Place(Follow(Path(opt.get('--root', '.')).resolve()), keep[1], opt['--env'], opt.get('--business-unit')); c = keep[0]
        if c == 'plan': there = pl.exists('integration'); own = not there or pl.ours(pl.status()); must, *_ = show(pl, settings(pl, there and own, sets)[1]); own or print(f'- {pl.env} already has an integration {pl.name} that does not run this project: it will be left untouched'); code = 1 if must or not own else 0
        else: code = deploy(pl, opt, sets, '--rebuild' in flags) if c == 'deploy' else watch(pl, seconds(opt.get('--for', '5m'))) if c == 'watch' else expose(pl, opt, '--rule-ready' in flags) if c == 'expose' else unexpose(pl, '--yes' in flags)
    except Away as e: print(f'nothing done, {e}'); code = 3
    sys.exit(code)


if __name__ == '__main__': main()
