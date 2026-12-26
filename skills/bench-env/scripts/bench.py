#!/usr/bin/env python3
"""Drive the bench on this machine: Mule CE, Camel and Citrus are plain programs, no container.

bench.py doctor [work/app]             JDKs, Maven, Citrus launcher; with an application, its Mule CE and its JDK
bench.py setup [work/app]              once per machine: the DataWeave CLI, the JDKs and Maven if absent, the Citrus and transformation runners,
                                       and the rmia CLI of RMIA Platform (--region <name> if yours is not platform.rmia.io);
                                       with an application: the Mule CE of the version it targets, and the JDK of that version
bench.py run <work/app> mule|camel     start the application, run the tests, collect the logs, stop everything, give the verdict

Application settings: bench/bench.yaml
  {port: 8081, env: local, mule: {key: value}, camel: {VARIABLE: value}, servers: {name: port}}
bench/services.yaml, optional: a Compose file for a real database or message queue. It is the only use of Docker.
"""
import argparse, hashlib, os, re, shutil, subprocess, sys, tarfile, time, urllib.request, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
import host, transform
from m2c import PLUGIN, load_json, load_yaml, fail, gate, slug

RUNNER = host.HOME / 'citrus-runner'


def runner_ready():
    src = PLUGIN / 'bench/citrus-runner'
    return all((RUNNER / f.relative_to(src)).is_file() and (RUNNER / f.relative_to(src)).read_bytes() == f.read_bytes() for f in [src / 'pom.xml', *(src / 'src').rglob('*.java')]) and (RUNNER / 'target/test-classes/m2c/MigrationIT.class').exists()


def doctor(ver=None, major=17):
    bad = [f'JDK {v} not found: bench.py setup, or set M2C_JAVA{v}' for v in sorted({17, 21, major}) if not host.find_java(v)]
    if not host.find_maven(): bad.append('Maven not found: bench.py setup')
    if ver and not host.find_mule(ver): bad.append(f'Mule CE {ver} not found: bench.py setup --mule {ver}')
    if not runner_ready(): bad.append('Citrus launcher not ready: bench.py setup')
    if transform.dw_available() and not transform.dw_exe().exists(): bad.append('DataWeave CLI not found: bench.py setup')
    if not transform.runner_ready(): bad.append('Camel transformation runner not ready: bench.py setup')
    if not host.find_rmia(): print('note: no rmia CLI, projects cannot be sent to RMIA Platform: bench.py setup')
    gate(bad, f'JDK 17 {host.find_java(17)}, JDK 21 {host.find_java(21)}, {f'Mule CE {ver} with JDK {major} {host.find_java(major)}, ' if ver else ''}Citrus launcher and transformation tools ready' + ('' if transform.dw_available() else ' (no DataWeave CLI for this machine: use verify_transform.py --mule)'))


def fetch(name, url, sha, into=host.HOME, algorithm='sha1'):
    z = host.HOME / 'download.zip'; print(f'downloading {name}', flush=True); urllib.request.urlretrieve(url, z)
    if hashlib.new(algorithm, z.read_bytes()).hexdigest() != sha: z.unlink(); fail(f'{name}: wrong checksum, file deleted')
    if url.endswith('.gz'):
        with tarfile.open(z) as f: f.extractall(into, **({'filter': 'data'} if hasattr(tarfile, 'data_filter') else {}))
    else:
        with zipfile.ZipFile(z) as f: f.extractall(into)
    z.unlink()


def setup(ver=None, major=17, region=None):
    host.HOME.mkdir(parents=True, exist_ok=True); rmia_setup(region)
    for v in sorted({17, 21, major}):
        if not host.find_java(v): url, sha = host.jdk_source(v); fetch(f'JDK {v} (190 MB)', url, sha, host.HOME / 'jdks', 'sha256')
    if not host.find_maven():
        fetch(f'Maven {host.MAVEN}', host.MAVEN_URL, host.MAVEN_SHA1)
        if os.name != 'nt': (host.HOME / f'apache-maven-{host.MAVEN}/bin/mvn').chmod(0o755)
    if ver and not host.find_mule(ver): fetch(f'Mule CE {ver} (120 to 190 MB)', host.MULE_URL.format(ver), load_json(PLUGIN / 'catalog/mule-ce.json').get(ver) or fail(f'Mule CE {ver} is not in catalog/mule-ce.json'))
    if not runner_ready():
        shutil.rmtree(RUNNER, ignore_errors=True); shutil.copytree(PLUGIN / 'bench/citrus-runner', RUNNER, ignore=shutil.ignore_patterns('target')); empty = host.HOME / 'no-tests'; empty.mkdir(exist_ok=True)
        print('preparing the Citrus launcher', flush=True); r = host.maven(['-q', 'verify', f'-Dm2c.tests={empty.as_posix()}', f'-Dm2c.reports={(empty / "out").as_posix()}', '-DfailIfNoTests=false'], RUNNER, 21)   # fills the Maven cache: runs are then offline
        if not runner_ready(): fail('Citrus launcher: ' + r.stdout[-1500:])
    if transform.dw_available() and not transform.dw_exe().exists():
        url, sha = transform.dw_source(); fetch(f'DataWeave CLI {transform.DW} (50 MB)', url, sha, transform.dw_exe().parents[1], 'sha256')
        if os.name != 'nt': transform.dw_exe().chmod(0o755)
    if not transform.runner_ready(): print('preparing the Camel transformation runner', flush=True); transform.runner_setup()
    doctor(ver, major)


def rmia_setup(region):
    """The rmia CLI, by its official installer, which checks the archive against its checksums. Never touches one already there."""
    if host.find_rmia(): return
    print('installing the rmia CLI', flush=True); nt = os.name == 'nt'; f = host.HOME / ('rmia-install.ps1' if nt else 'rmia-install.sh')
    try: urllib.request.urlretrieve(f'https://github.com/cml-x/rmia-cli/releases/latest/download/install.{"ps1" if nt else "sh"}', f)
    except OSError as e: fail(f'rmia CLI: installer not downloaded ({e})')
    if nt: cmd = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(f), *(['-Region', region] if region else [])]
    else:   # without rights on /usr/local/bin, the user's own folder rather than a password prompt
        d = Path('/usr/local/bin') if os.access('/usr/local/bin', os.W_OK) else Path.home() / '.local/bin'; cmd = ['sh', str(f), '--dir', str(d), *(['--region', region] if region else [])]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL); f.unlink()
    if not host.find_rmia(): fail('rmia CLI: ' + (r.stdout + r.stderr)[-800:])
    print((r.stdout + (r.stderr if r.returncode else '')).strip() + '\nTo publish the migrated projects, sign in once: rmia login (rmia login --no-browser on a server), then rmia set-bu', flush=True)


def services(f, *what): return subprocess.run(['docker', 'compose', '-p', f'm2c-{slug(f.parents[1].name)}', '-f', str(f), *what], capture_output=True, text=True, encoding='utf-8', errors='replace')


def wait(ready, failed, p, limit):
    t = time.time()
    while time.time() - t < limit:
        if ready(): return round(time.time() - t)
        if failed() or p.poll() is not None: return None
        time.sleep(.5)


def answers(url):
    try: return urllib.request.urlopen(url, timeout=2).status == 200
    except OSError: return False


def run(work, target, limit):
    work = work.resolve(); f = work / 'bench/bench.yaml'; cfg = (load_yaml(f) or {}) if f.exists() else {}; port = cfg.get('port', 8081)
    art = work / ('dist/mule/app.jar' if target == 'mule' else 'dist/camel/quarkus-run.jar')
    if not art.exists(): fail(f'{art} is missing')
    if target == 'camel' and not (work / 'baseline/LOCK').exists(): fail('tests are not frozen: run baseline-freeze first')
    if target == 'mule' and not (work / 'contract/openapi.yaml').exists(): print('note: no contract/openapi.yaml yet. It is frozen with the tests: if the application has a contract, convert it first (raml-to-openapi), otherwise both runs will have to be done again', flush=True)
    srv = work / 'tests/servers.yaml'; ports = {n: (cfg.get('servers') or {}).get(n, s['port']) for n, s in ((load_yaml(srv) or {}) if srv.exists() else {}).items()}
    taken = [p for p in (port, *ports.values()) if host.busy(p)]
    if taken: fail(f'port {", ".join(map(str, taken))} already used by another program: free it, or change bench/bench.yaml (port, servers)')
    out = work / 'runs' / f"{time.strftime('%Y%m%d-%H%M%S')}-{target}"; out.mkdir(parents=True); log = out / 'app.log'; svc = work / 'bench/services.yaml'; p = None; took = None
    try:
        if svc.exists():
            try: r = services(svc, 'up', '-d', '--wait')
            except FileNotFoundError: fail('bench/services.yaml needs Docker, or a local service of your own')
            if r.returncode: fail('bench/services.yaml did not start: ' + r.stderr[-600:])
        if target == 'mule':
            m = host.app_mule(work); print(f"Mule CE {m['ce']}, JDK {m['java']}; the application declares {m['declared']}", flush=True); home = host.mule_copy(host.mule_home(version=m['ce']), host.HOME / 'run' / slug(work.name)); shutil.copyfile(art, home / 'apps/app.jar'); ml = home / 'logs/mule.log'
            text = lambda: ml.read_text(encoding='utf-8', errors='replace') if ml.exists() else ''
            p = host.mule_start(home, {**({'env': cfg['env']} if cfg.get('env') else {}), **(cfg.get('mule') or {})}, log, m['java'])
            took = wait(lambda: re.search(r'\* app +\*.*DEPLOYED', text()), lambda: 'Failed to deploy artifact' in text(), p, limit)
        else:
            health = host.free_port(); j = host.java(21) / 'bin/java'
            p = host.start([j, *(f'-D{k}={v}' for k, v in host.LOCALE.items()), f'-Dquarkus.http.port={port}', f'-Dquarkus.management.port={health}', '-jar', art], host.env(21, SUT_PORT=str(port), QUARKUS_OTEL_SDK_DISABLED='true', **{k: str(v) for k, v in (cfg.get('camel') or {}).items()}), log)
            took = wait(lambda: answers(f'http://127.0.0.1:{health}/observe/health/ready'), lambda: False, p, limit)
        if took is not None:
            print(f'{target} ready after {took} s', flush=True)
            r = host.maven(['-q', '-o', 'verify', f'-Dm2c.tests={(work / "tests").as_posix()}', f'-Dm2c.reports={out.as_posix()}', f'-Dsut.url=http://localhost:{port}', *(f'-D{n}.port={v}' for n, v in ports.items())], RUNNER, 21)
            (out / 'citrus.log').write_text(r.stdout + r.stderr, encoding='utf-8')
    finally:
        if p: host.stop(p)
        if svc.exists(): services(svc, 'down', '-v')
    if target == 'mule':
        for l in (home / 'logs').glob('mule*.log'):   # the application's own log, then the server's
            with open(log, 'ab') as o: o.write(l.read_bytes())
    if took is None:
        subprocess.run([sys.executable, str(PLUGIN / 'skills/capitalize/scripts/pitfalls.py'), 'match', str(log)]); gate([f'{target} did not start: {log}'], '')
    sys.exit(subprocess.run([sys.executable, str(PLUGIN / 'skills/parity-run/scripts/collect.py'), str(work), target, str(out)]).returncode)


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = ap.add_subparsers(dest='c', required=True)
for c in ('doctor', 'setup'): x = sp.add_parser(c); x.add_argument('work', type=Path, nargs='?'); x.add_argument('--mule', help='a Mule CE version, without an application'); x.add_argument('--region', default=os.environ.get('M2C_RMIA_REGION'), help='region of RMIA Platform, for the first installation of rmia')
r = sp.add_parser('run'); r.add_argument('work', type=Path); r.add_argument('target', choices=['mule', 'camel']); r.add_argument('--wait', type=int, default=180)
a = ap.parse_args()
if a.c == 'run': run(a.work, a.target, a.wait)
else:
    m = host.app_mule(a.work) if a.work else {'ce': a.mule, 'java': host.mule_java(a.mule)} if a.mule else {'ce': None, 'java': 17}
    doctor(m['ce'], m['java']) if a.c == 'doctor' else setup(m['ce'], m['java'], a.region)
