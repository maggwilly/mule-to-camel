"""What the bench needs on this machine: two JDKs, Maven, Mule CE. Nothing is installed system-wide.

M2C_HOME (default ~/.m2c) holds Mule CE, the Citrus launcher and the caches: outside the toolbox, so that the repository stays clean.
M2C_JAVA17, M2C_JAVA21 and M2C_MULE_HOME override the search.
"""
import json, os, platform, re, shutil, signal, socket, subprocess, urllib.request
from pathlib import Path
from m2c import fail

MULE = '4.9.0'
MULE_SHA1 = 'ca04b678053d9de18fce25827610f6615ca0d7ee'
MULE_URL = f'https://repository.mulesoft.org/nexus/content/repositories/releases/org/mule/distributions/mule-standalone/{MULE}/mule-standalone-{MULE}.zip'
MAVEN = '3.9.9'
MAVEN_SHA1 = '3a9f28ed5232fe3009d63d84a69fc4211ac086b5'
MAVEN_URL = f'https://repo1.maven.org/maven2/org/apache/maven/apache-maven/{MAVEN}/apache-maven-{MAVEN}-bin.zip'
HOME = Path(os.environ.get('M2C_HOME') or Path.home() / '.m2c')
# The server's language, time zone and encoding change what DataWeave writes: the same values on every machine.
LOCALE = {'file.encoding': 'UTF-8', 'user.language': 'en', 'user.country': 'US', 'user.timezone': 'UTC'}


def find_java(major):
    """A JDK of exactly this version: the variable, JAVA_HOME, then the usual folders."""
    roots = [HOME / 'jdks', Path.home() / '.jdks', Path.home() / '.sdkman/candidates/java', *(Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / d for d in ('Java', 'Microsoft', 'Eclipse Adoptium', 'Amazon Corretto', 'Zulu')), Path('/usr/lib/jvm'), Path('/Library/Java/JavaVirtualMachines')]
    named = [Path(v) for v in (os.environ.get(f'M2C_JAVA{major}'), os.environ.get('JAVA_HOME')) if v]
    for d in [*named, *(p for r in roots if r.is_dir() for p in sorted(r.iterdir(), reverse=True))]:
        d = d / 'Contents/Home' if (d / 'Contents/Home').is_dir() else d; rel = d / 'release'
        if rel.is_file() and re.search(rf'JAVA_VERSION="{major}[."]', rel.read_text(errors='replace')) and (shutil.which('javac', path=str(d / 'bin'))): return d


def jdk_source(major):
    """Latest Eclipse Temurin JDK of this version for this machine: (address, SHA-256), as published by Adoptium."""
    system = {'Windows': 'windows', 'Linux': 'linux', 'Darwin': 'mac'}.get(platform.system()); arch = {'x86_64': 'x64', 'amd64': 'x64', 'aarch64': 'aarch64', 'arm64': 'aarch64'}.get(platform.machine().lower())
    url = f'https://api.adoptium.net/v3/assets/latest/{major}/hotspot?os={system}&architecture={arch}&image_type=jdk'
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'm2c'}), timeout=60) as r: p = json.load(r)[0]['binary']['package']; return p['link'], p['checksum']
    except (OSError, LookupError, ValueError) as e: fail(f'no JDK {major} to download for this machine ({e}): install it, or set M2C_JAVA{major} to its folder')


def java(major): return find_java(major) or fail(f'JDK {major} not found: run bench.py setup, or set M2C_JAVA{major} to its folder')


def find_mule():
    for d in (os.environ.get('M2C_MULE_HOME'), HOME / f'mule-standalone-{MULE}'):
        if d and (Path(d) / 'lib/mule').is_dir(): return Path(d)


def find_maven():
    own = HOME / f'apache-maven-{MAVEN}/bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    return shutil.which('mvn') or (str(own) if own.exists() else None)


def mule_home(given=None): return Path(given) if given else find_mule() or fail('Mule CE not found: run bench.py setup, or set M2C_MULE_HOME')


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
    if not (dest / 'lib/mule').is_dir(): shutil.rmtree(dest, ignore_errors=True); shutil.copytree(home, dest, ignore=shutil.ignore_patterns('logs', '.mule', 'apps'), copy_function=put)
    for d in ('apps', 'logs', '.mule'): shutil.rmtree(dest / d, ignore_errors=True)
    for d in ('apps', 'logs'): (dest / d).mkdir(exist_ok=True)
    return dest


def mule_start(run, props, out):
    exe = ['cmd', '/c', str(run / 'bin/mule.bat')] if os.name == 'nt' else [str(run / 'bin/mule')]
    for f in [*(run / 'bin').glob('*'), *(run / 'lib/boot/tanuki/exec').glob('*')]:
        if os.name != 'nt' and f.is_file(): f.chmod(0o755)   # the zip does not carry the rights
    return start([*exe, 'console', *(f'-M-D{k}={v}' for k, v in {**LOCALE, **props}.items())], env(17, MULE_HOME=str(run), MULE_BASE=str(run)), out)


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
