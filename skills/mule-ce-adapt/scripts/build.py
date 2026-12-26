#!/usr/bin/env python3
"""Build the CE copy and check the JAR before any deployment: build.py <work/app> [--mule-home <Mule CE>]

Delivers dist/mule/app.jar, the only file that changes from one project to the next on the bench.
Uses this machine's Maven, and the Mule CE and JDK of the version the application targets (preflight.py chose it, bench.py setup <work/app> installs it).
Checks: Enterprise-only module, Mule version too recent, Java version unknown to the runtime.
A module that is too recent is lowered to its latest compatible version. When another module pulls it in (sockets by HTTP),
that other module is lowered: Maven and Mule always go back to the version the parent asks for.
"""
import argparse, io, json, os, re, shutil, subprocess, sys, urllib.request, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
import host
from m2c import PLUGIN, load_json, save_json, gate, fail

REPO = 'https://repository.mulesoft.org/nexus/content/repositories/public/'


def vtuple(v): return tuple(int(x) for x in re.findall(r'\d+', v)[:3])


def java_constants(blob, descriptor):
    """Java versions named by the module's main class, the only one that carries the annotation."""
    name = ((descriptor.get('extensionModelLoaderDescriptor') or {}).get('attributes') or {}).get('type')
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        try: return {int(x) for x in re.findall(rb'JAVA_(\d+)', z.read(name.replace('.', '/') + '.class'))} if name else set()
        except KeyError: return set()


def runtime(home):
    lib = home / 'lib/mule'; api = next(lib.glob('mule-sdk-api-*.jar'), None)
    ver = next((re.search(r'(\d+\.\d+\.\d+)', p.name)[1] for p in lib.glob('mule-core-4*.jar')), None) or re.search(r'4\.\d+\.\d+', str(home))[0]
    if not api: return ver, None   # before 4.5 the runtime does not read the Java versions a module names
    with zipfile.ZipFile(api) as z: known = {int(x) for x in re.findall(rb'JAVA_(\d+)', z.read('org/mule/sdk/api/meta/JavaVersion.class'))}
    return ver, known


def build(app, repo, major): return host.maven(['-s', PLUGIN / 'bench/mule-settings.xml', *([f'-Dmaven.repo.local={repo}'] if repo else []), 'clean', 'package', '-DskipTests'], app, major)


def inspect(jar, ver, known):
    bad = []
    with zipfile.ZipFile(jar) as z:
        for n in z.namelist():
            if not n.endswith('-mule-plugin.jar'): continue
            blob = z.read(n); parts = n.split('/'); g, a, v = '.'.join(parts[1:-3]), parts[-3], parts[-2]
            with zipfile.ZipFile(io.BytesIO(blob)) as p:
                try: d = json.loads(p.read('META-INF/mule-artifact/mule-artifact.json'))
                except KeyError: d = {}
            if d.get('requiredProduct') == 'MULE_EE': bad.append((g, a, v, 'enterprise', 'is reserved for Mule Enterprise'))
            elif vtuple(d.get('minMuleVersion', '4.0.0')) > vtuple(ver): bad.append((g, a, v, 'version', f"requires Mule {d['minMuleVersion']}"))
            elif known and java_constants(blob, d) - known: bad.append((g, a, v, 'java', f'names Java {max(java_constants(blob, d))}, unknown to Mule {ver}'))
    return bad


def fetch(path):
    try: return urllib.request.urlopen(REPO + path, timeout=60).read()
    except OSError: return None


def pom_chain(g, a, v):
    for _ in range(5):
        t = (fetch(f"{g.replace('.', '/')}/{a}/{v}/{a}-{v}.pom") or b'').decode('utf-8', 'replace')
        if not t: return
        yield t
        m = re.search(r'<parent>.*?</parent>', t, re.S)
        if not m: return
        g, a, v = (re.search(f'<{k}>([^<]+)', m[0])[1] for k in ('groupId', 'artifactId', 'version'))


def modules_of(g, a, v):
    """Mule modules requested by a module: {(group, artifact): version}."""
    chain = list(pom_chain(g, a, v)); props = {}
    for t in reversed(chain):
        for block in re.findall(r'<properties>(.*?)</properties>', t, re.S): props.update(re.findall(r'<([\w.-]+)>([^<]*)</', block))
    out = {}
    for t in chain:
        for d in re.findall(r'<dependency>(.*?)</dependency>', re.sub(r'<exclusions>.*?</exclusions>', '', t, flags=re.S), re.S):
            f = dict(re.findall(r'<(\w+)>([^<]+)</', d))
            if f.get('classifier') == 'mule-plugin' and f.get('scope') != 'test' and f.get('version'):
                ver = re.sub(r'\$\{([^}]+)\}', lambda m: props.get(m[1], m[0]), f['version']); out.setdefault((f['groupId'], f['artifactId']), ver)
    return out


def fits(g, a, x, ver, known, seen=()):
    """Do the module and all those it requests run on this runtime?"""
    if (g, a) in seen: return True
    blob = fetch(f"{g.replace('.', '/')}/{a}/{x}/{a}-{x}-mule-plugin.jar")
    if not blob: return False
    with zipfile.ZipFile(io.BytesIO(blob)) as p:
        try: d = json.loads(p.read('META-INF/mule-artifact/mule-artifact.json'))
        except KeyError: d = {}
    if d.get('requiredProduct') == 'MULE_EE' or vtuple(d.get('minMuleVersion', '4.0.0')) > vtuple(ver) or known and java_constants(blob, d) - known: return False
    return all(fits(cg, ca, cv, ver, known, (*seen, (g, a))) for (cg, ca), cv in modules_of(g, a, x).items() if re.fullmatch(r'[\d.]+', cv))


def compatible(g, a, v, ver, known):
    meta = (fetch(f"{g.replace('.', '/')}/{a}/maven-metadata.xml") or b'').decode()
    vs = [x for x in re.findall(r'<version>(\d+\.\d+\.\d+)</version>', meta) if vtuple(x) < vtuple(v) and vtuple(x)[0] == vtuple(v)[0]]
    return next((x for x in sorted(vs, key=vtuple, reverse=True)[:15] if fits(g, a, x, ver, known)), None)


def owners(jar, g, a, v):
    """Modules of the JAR that request this module."""
    with zipfile.ZipFile(jar) as z: all_ = [n.split('/') for n in z.namelist() if n.endswith('-mule-plugin.jar')]
    return [('.'.join(p[1:-3]), p[-3], p[-2]) for p in all_ if p[-3] != a and modules_of('.'.join(p[1:-3]), p[-3], p[-2]).get((g, a)) == v]


def pin(pom, g, a, x):
    """Pin the version in the direct dependency and in dependencyManagement.

    Both are needed: a version managed by the parent POM also applies to the requests
    of the other modules, and Mule keeps the most recent version it finds.
    """
    t = pom.read_text(encoding='utf-8')
    dep = f'<dependency><groupId>{g}</groupId><artifactId>{a}</artifactId><version>{x}</version><classifier>mule-plugin</classifier></dependency>'
    t, n = re.subn(rf'<dependency>(?:(?!</dependency>).)*<artifactId>{re.escape(a)}</artifactId>(?:(?!</dependency>).)*</dependency>', lambda m: dep, t, flags=re.S)
    block = re.search(r'<dependencyManagement>.*?</dependencyManagement>', t, re.S)
    if not block: t = t.replace('</project>', f'    <dependencyManagement><dependencies>{dep}</dependencies></dependencyManagement>\n</project>')
    elif f'<artifactId>{a}</artifactId>' not in block[0]: t = t.replace(block[0], re.sub(r'(<dependencies>)', lambda m: m[1] + dep, block[0], count=1))
    pom.write_text(t, encoding='utf-8')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('work', type=Path); ap.add_argument('--mule-home', type=Path); ap.add_argument('--repo')
    a = ap.parse_args(); app = (a.work / 'mule-ce').resolve(); want = host.app_mule(a.work); ver, known = runtime(host.mule_home(a.mule_home, want['ce'])); pins = []
    # Incompatibilities already found on other projects: fixed before building, with no second pass.
    memory = PLUGIN / 'knowledge/module-pins.json'; mem = load_json(memory, {'': 0})
    declared = {(d.get('groupId'), d.get('artifactId')): d.get('version') for d in load_json(a.work / 'analysis/inventory.json')['dependencies']}
    for k, x in (mem.get(ver) or {}).items():
        g, art, v = k.split(':')
        if declared.get((g, art)) == v: pin(app / 'pom.xml', g, art, x); pins.append({'module': art, 'from': v, 'to': x, 'reason': 'known incompatibility'}); print(f'{art} {v} lowered to {x} (seen before)', flush=True)
    for _ in range(4):
        r = build(app, a.repo, want['java']); (a.work / 'analysis/mule-build.log').write_text(r.stdout + r.stderr, encoding='utf-8')
        if r.returncode:
            subprocess.run([sys.executable, str(PLUGIN / 'skills/capitalize/scripts/pitfalls.py'), 'match', str(a.work / 'analysis/mule-build.log')])
            gate([l[:400] for l in r.stdout.splitlines() if l.startswith('[ERROR]') and len(l) > 12][:4] or [r.stderr[-400:]], '')
        jar = next((app / 'target').glob('*-mule-application.jar')); bad = inspect(jar, ver, known); left = []
        for g, art, v, why, msg in bad:
            up = [] if why == 'enterprise' else owners(jar, g, art, v)
            if up: msg = f'requests {art} {v}, which {msg}'; g, art, v = up[0]
            x = None if why == 'enterprise' else compatible(g, art, v, ver, known)
            if x: pin(app / 'pom.xml', g, art, x); pins.append({'module': art, 'from': v, 'to': x, 'reason': msg}); mem.setdefault(ver, {})[f'{g}:{art}:{v}'] = x; mem.pop('', None); save_json(memory, mem); print(f'{art} {v} {msg}: lowered to {x}', flush=True)
            else: left.append(f'{art} {v} {msg}, no compatible version')
        if left: gate(left, '')
        if not bad: break
    else: gate([f'{x[1]} {x[2]} {x[4]}: pinning was not enough' for x in bad], '')
    out = a.work / 'dist/mule/app.jar'; out.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(jar, out)
    save_json(a.work / 'analysis/mule-build.json', {'mule': ver, 'jdk': want['java'], 'java': sorted(known or []), 'pins': pins, 'size': out.stat().st_size})
    gate([], f'{out} ready for Mule {ver}')


main()
