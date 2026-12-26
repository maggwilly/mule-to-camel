"""What the bench needs on this machine: two JDKs, Maven, Mule CE. Nothing is installed system-wide.

M2C_HOME (default ~/.m2c) holds Mule CE, the Citrus launcher and the caches: outside the toolbox, so that the repository stays clean.
M2C_JAVA17, M2C_JAVA21 and M2C_MULE_HOME override the search.
"""
import json, os, platform, re, shutil, signal, socket, subprocess, urllib.request
from pathlib import Path
from m2c import PLUGIN, load_json, parse, fail

MULE = '4.9.0'   # only for what belongs to no application: verify_functions.py
MULE_URL = 'https://repository.mulesoft.org/nexus/content/repositories/releases/org/mule/distributions/mule-standalone/{0}/mule-standalone-{0}.zip'
MAVEN = '3.9.9'
MAVEN_SHA1 = '3a9f28ed5232fe3009d63d84a69fc4211ac086b5'
MAVEN_URL = f'https://repo1.maven.org/maven2/org/apache/maven/apache-maven/{MAVEN}/apache-maven-{MAVEN}-bin.zip'
HOME = Path(os.environ.get('M2C_HOME') or Path.home() / '.m2c')
# The server's language, time zone and encoding change what DataWeave writes: the same values on every machine.
LOCALE = {'file.encoding': 'UTF-8', 'stdout.encoding': 'UTF-8', 'stderr.encoding': 'UTF-8', 'user.language': 'en', 'user.country': 'US', 'user.timezone': 'UTC'}


def find_java(major):
    """A JDK of exactly this version: the variable, JAVA_HOME, then the usual folders."""
    roots = [HOME / 'jdks', Path.home() / '.jdks', Path.home() / '.sdkman/candidates/java', *(Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / d for d in ('Java', 'Microsoft', 'Eclipse Adoptium', 'Amazon Corretto', 'Zulu')), Path('/usr/lib/jvm'), Path('/Library/Java/JavaVirtualMachines')]
    named = [Path(v) for v in (os.environ.get(f'M2C_JAVA{major}'), os.environ.get('JAVA_HOME')) if v]
    for d in [*named, *(p for r in roots if r.is_dir() for p in sorted(r.iterdir(), reverse=True))]:
        d = d / 'Contents/Home' if (d / 'Contents/Home').is_dir() else d; rel = d / 'release'
        if rel.is_file() and re.search(rf'JAVA_VERSION="{"1[.]8" if major == 8 else major}[."]', rel.read_text(errors='replace')) and (shutil.which('javac', path=str(d / 'bin'))): return d


def jdk_source(major):
    """Latest Eclipse Temurin JDK of this version for this machine: (address, SHA-256), as published by Adoptium."""
    system = {'Windows': 'windows', 'Linux': 'linux', 'Darwin': 'mac'}.get(platform.system()); arch = {'x86_64': 'x64', 'amd64': 'x64', 'aarch64': 'aarch64', 'arm64': 'aarch64'}.get(platform.machine().lower())
    url = f'https://api.adoptium.net/v3/assets/latest/{major}/hotspot?os={system}&architecture={arch}&image_type=jdk'
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'm2c'}), timeout=60) as r: p = json.load(r)[0]['binary']['package']; return p['link'], p['checksum']
    except (OSError, LookupError, ValueError) as e: fail(f'no JDK {major} to download for this machine ({e}): install it, or set M2C_JAVA{major} to its folder')


def java(major): return find_java(major) or fail(f'JDK {major} not found: run bench.py setup, or set M2C_JAVA{major} to its folder')


numbers = lambda v: tuple(int(x) for x in re.findall(r'\d+', v))


def declared_mule(app):
    """The Mule version an application targets: (version, where it is written). The POM names the runtime it is deployed on, mule-artifact.json only a minimum."""
    props, found, pom = {}, None, app / 'pom.xml'
    for _ in range(6):   # the application's POM, then its local parents; the nearest value wins
        if not pom.is_file(): break
        root = parse(pom.read_bytes()); up = next((c for c in root.children if c.local == 'parent'), None); rel = None if up is None else next((c for c in up.children if c.local == 'relativePath'), None)
        for c in root.children:
            if c.local == 'properties': [props.setdefault(x.local, (x.text or '').strip()) for x in c.children]
        for x in root.walk():
            if x.local in ('muleVersion', 'runtimeVersion') and (x.text or '').strip() and not found: found = (x.text.strip(), x.local)
        if up is None or (rel is not None and not (rel.text or '').strip()): break
        pom = (pom.parent / (rel.text.strip() if rel is not None else '../pom.xml')).resolve(); pom = pom / 'pom.xml' if pom.is_dir() else pom
    def value(v):
        for _ in range(5): v = re.sub(r'\$\{([^}]+)\}', lambda m: props.get(m[1], ''), v)
        return v
    least = str(load_json(app / 'mule-artifact.json', {}).get('minMuleVersion') or '')
    for v, where in ((props.get('app.runtime', ''), 'app.runtime in pom.xml'), (found[0] if found else '', f'{found[1]} in pom.xml' if found else ''), (least, 'minMuleVersion in mule-artifact.json')):
        v = re.match(r'4\.\d+(\.\d+)?(-\d{8})?', value(v))
        if v: return (least, 'minMuleVersion in mule-artifact.json, higher than the POM') if least and numbers(least)[:3] > (*numbers(v[0]), 0)[:3] else (v[0], where)
    return None, 'no version in pom.xml nor in mule-artifact.json'


def ce_release(wanted):
    """The published Mule CE release for this version: the same one, else the closest of the same 4.x line, never another line."""
    line = [v for v in load_json(PLUGIN / 'catalog/mule-ce.json') if numbers(v)[:2] == numbers(wanted)[:2]]; line.sort(key=numbers)
    if wanted in line: return wanted
    return next((v for v in reversed(line) if numbers(v) <= numbers(wanted)), line[0] if line else None)


def mule_java(version, app=None):
    """The JDK of a Mule version: 8 up to 4.5; 8 or 17 from 4.6 to 4.8, as the application declares; 17 from 4.9."""
    n = numbers(version)[:2]; says = map(str, load_json(app / 'mule-artifact.json', {}).get('javaSpecificationVersions') or []) if app else []
    return 17 if n >= (4, 9) or n >= (4, 6) and '17' in says else 8


def app_mule(work):
    """What preflight chose for this application: {'declared', 'from', 'ce', 'java'}."""
    return load_json(work / 'analysis/preflight.json', {}).get('mule') or fail(f'{work}: Mule version unknown, run preflight.py <application> {work}')


def find_mule(version=MULE):
    for d in (os.environ.get('M2C_MULE_HOME'), HOME / f'mule-standalone-{version}'):
        if d and (Path(d) / 'lib/mule').is_dir() and (Path(d) / f'lib/mule/mule-core-{version}.jar').is_file(): return Path(d)


def find_maven():
    own = HOME / f'apache-maven-{MAVEN}/bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    return shutil.which('mvn') or (str(own) if own.exists() else None)


def find_rmia():
    """The rmia CLI of RMIA Platform: M2C_RMIA, the PATH, or the folders its installer uses (a new PATH is only seen by new terminals)."""
    exe = 'rmia.exe' if os.name == 'nt' else 'rmia'; near = [Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'Programs/rmia' / exe] if os.name == 'nt' else [Path('/usr/local/bin') / exe, Path.home() / '.local/bin' / exe]
    return os.environ.get('M2C_RMIA') or shutil.which('rmia') or next((str(p) for p in near if p.is_file()), None)


def mule_home(given=None, version=MULE): return Path(given) if given else find_mule(version) or fail(f'Mule CE {version} not found: run bench.py setup --mule {version}, or set M2C_MULE_HOME')


def env(major, **more):
    j = java(major); return {**os.environ, 'JAVA_HOME': str(j), 'PATH': str(j / 'bin') + os.pathsep + os.environ['PATH'], 'LANG': 'C.UTF-8', **more}


def maven(args, cwd, major):
    mvn = find_maven() or fail('Maven not found: run bench.py setup')
    return subprocess.run([mvn, '-B', '-ntp', *map(str, args)], cwd=cwd, env=env(major), capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)


def mule_copy(home, dest):
    """A private runtime. Libraries are linked, not copied; what Mule rewrites (conf, bin) is copied."""
    def put(s, d):
        if re.search(r'[\\/](lib|services)[\\/]', s[len(str(home)):]):
            try: os.link(s, d); return d
            except OSError: pass
        return shutil.copy2(s, d)
    core = next((home / 'lib/mule').glob('mule-core-4*.jar')).name
    if not (dest / 'lib/mule' / core).is_file(): shutil.rmtree(dest, ignore_errors=True); shutil.copytree(home, dest, ignore=shutil.ignore_patterns('logs', '.mule', 'apps'), copy_function=put)
    for d in ('apps', 'logs', '.mule'): shutil.rmtree(dest / d, ignore_errors=True)
    for d in ('apps', 'logs'): (dest / d).mkdir(exist_ok=True)
    return dest


def mule_start(run, props, out, major=17):
    exe = ['cmd', '/c', str(run / 'bin/mule.bat')] if os.name == 'nt' else [str(run / 'bin/mule')]
    for f in [*(run / 'bin').glob('*'), *(run / 'lib/boot/tanuki/exec').glob('*')]:
        if os.name != 'nt' and f.is_file(): f.chmod(0o755)   # the zip does not carry the rights
    # Not -M-D on the command line: Mule 4.2 starts without a word and ignores them, simulated addresses included. The JVM reads this variable whatever the version.
    opts = ' '.join(f'"-D{k}={v}"' for k, v in {**LOCALE, **props}.items())
    return start([*exe, 'console'], env(major, MULE_HOME=str(run), MULE_BASE=str(run), JAVA_TOOL_OPTIONS=opts), out)


def start(cmd, environ, out):
    with open(out, 'wb') as f: return subprocess.Popen([str(c) for c in cmd], env=environ, stdin=subprocess.DEVNULL, stdout=f, stderr=f, start_new_session=os.name != 'nt')


def stop(p):
    """Stop a program started here, with its children, and nothing else."""
    if os.name == 'nt': subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True)
    else:
        try: os.killpg(p.pid, signal.SIGTERM)
        except ProcessLookupError: pass
    try: p.wait(20)
    except subprocess.TimeoutExpired: pass
    if os.name != 'nt':   # what ignored the request, in the group created by start()
        try: os.killpg(p.pid, signal.SIGKILL); p.wait(10)
        except (ProcessLookupError, PermissionError, subprocess.TimeoutExpired): pass


def busy(port):
    with socket.socket() as s: s.settimeout(.5); return s.connect_ex(('127.0.0.1', int(port))) == 0


def free_port():
    with socket.socket() as s: s.bind(('127.0.0.1', 0)); return s.getsockname()[1]
