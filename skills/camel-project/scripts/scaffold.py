#!/usr/bin/env python3
"""Create the base of the Camel Quarkus project, or check a written project.

scaffold.py init  <work/app>    the blank template with this application's name, extensions and settings, support classes, contract. Overwrites nothing.
scaffold.py pom   <work/app>    regenerate pom.xml from the routes and .camel.json (never edit pom.xml by hand)
scaffold.py check <work/app>    every flow has its route, every step used exists, no Mule leftover, no plain-text secret, Java kept to a justified minimum
scaffold.py build <work/app>    regenerate the POM, build and deliver dist/camel (quarkus-app)
"""
import json, re, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib')); sys.path.insert(0, str(Path(__file__).resolve().parent))
import host, pom as gen
from m2c import PLUGIN, french, load_json, load_yaml, save_json, trace_rows, fail, gate, slug

HERE = Path(__file__).resolve().parents[1]
SHARED = {'M2cFunctions'}   # same code in every project that calls $dw functions
MAX_BEANS, MAX_LINES = 3, 60   # above, a person approves: the design is probably wrong
# What a component already does has no place in a bean.
HAS_COMPONENT = {r'java\.net\.(http|URL|HttpURLConnection)|okhttp|org\.apache\.hc|jakarta\.ws\.rs\.client': 'http', r'java\.sql|javax\.sql|jakarta\.persistence': 'sql', r'jakarta\.jms|javax\.jms': 'jms',
                 r'org\.apache\.kafka': 'kafka', r'java\.nio\.file\.Files|java\.io\.File\b': 'file', r'jakarta\.mail': 'smtp', r'com\.dashjoin': 'jsonata', r'javax\.xml\.(transform|parsers|xpath)': 'xslt-saxon or xpath',
                 r'RouteBuilder|ProducerTemplate': 'YAML routes', r'Thread\.sleep|java\.util\.concurrent': 'delay, seda, split or multicast'}


def functions_class():
    java = (PLUGIN / 'skills/dataweave-to-jsonata/templates/M2cFunctions.java').read_text(encoding='utf-8')
    imports = ''.join(f'import {i};\n' for i in ('io.quarkus.runtime.annotations.RegisterForReflection', 'jakarta.enterprise.context.ApplicationScoped', 'jakarta.inject.Named'))
    return 'package m2c;\n\n' + java.replace('import java.math.BigDecimal;', imports + 'import java.math.BigDecimal;', 1).replace('public class M2cFunctions {', '@ApplicationScoped\n@Named("dw")\n@RegisterForReflection\npublic class M2cFunctions implements org.apache.camel.component.jsonata.JsonataFrameBinding {').replace('    public void bindToFrame', '    @Override\n    public void bindToFrame')


def uses_dw(res): return any('$dw' in f.read_text(encoding='utf-8') for f in (res / 'mapping').rglob('*.jsonata'))


def check_java(work, text, cat):
    """Java is the last resort: each project class is justified in camel/JAVA.yaml, small, used, and does nothing a component does."""
    src = work / 'camel/src/main/java'; f = work / 'camel/JAVA.yaml'; why = (load_yaml(f) or {}) if f.exists() else {}; bad = []
    files = {p.stem: p for p in src.rglob('*.java')}; own = {n: p for n, p in files.items() if n not in SHARED}
    for n in SHARED & set(files):
        if files[n].read_text(encoding='utf-8') != functions_class(): bad.append(f'{n}.java differs from its template: change the template (capitalize skill), then delete the file and run init again')
    dw = uses_dw(work / 'camel/src/main/resources')
    if dw and 'M2cFunctions' not in files: bad.append('a .jsonata calls $dw…: run scaffold.py init again to add M2cFunctions')
    if not dw and 'M2cFunctions' in files: bad.append('M2cFunctions.java is not used by any .jsonata: delete it')
    for n, p in own.items():
        t = p.read_text(encoding='utf-8'); w = why.get(n) or {}; code = [l for l in t.splitlines() if l.strip() and not re.match(r'\s*(//|/?\*|import |package )', l)]
        if len(str(w.get('need') or '')) < 20: bad.append(f'{n}.java: not justified in camel/JAVA.yaml (need, considered)')
        if w.get('from') == 'mule':   # class of the original project, reused as is
            if not any(x.endswith(f'/{n}.java') for x in load_json(work / 'analysis/inventory.json').get('java', [])): bad.append(f'{n}.java: from: mule, but the source application has no such class')
            continue
        tried = w.get('considered') or {}
        if not tried: bad.append(f'{n}.java: list the catalogue components considered and why each one fails')
        for c, r in tried.items():
            if c not in cat: bad.append(f'{n}.java: {c} is not in the Camel Quarkus catalogue')
            elif len(str(r or '')) < 15: bad.append(f'{n}.java: say why {c} does not fit')
        for rx, c in HAS_COMPONENT.items():
            if re.search(rx, t): bad.append(f'{n}.java does the work of a component: use {c}')
        if len(code) > MAX_LINES and not w.get('approvedBy'): bad.append(f'{n}.java: {len(code)} lines of code, {MAX_LINES} at most without approvedBy')
        bean = re.search(r'@Named\("([^"]+)"\)', t)
        if bean and not re.search(rf'\b{re.escape(bean[1])}\b', text): bad.append(f'{n}.java: no route uses the bean {bean[1]}')
    new = [n for n in own if (why.get(n) or {}).get('from') != 'mule']
    if len(new) > MAX_BEANS and not all((why.get(n) or {}).get('approvedBy') for n in new): bad.append(f'{len(new)} project classes, {MAX_BEANS} at most without approvedBy on each: look for a component again')
    bad += [f'JAVA.yaml: {n} has no class' for n in why if n not in own]
    return bad, len(own)


def start(work, inv, dep):
    """The files of a new project: the blank template, plus what this application needs."""
    blank = HERE / 'templates/blank'; name = slug(inv['app']); read = lambda p: (blank / p).read_text(encoding='utf-8')
    contract = (work / 'contract/openapi.yaml').exists()
    meta = json.loads(read('.camel.json')); meta.update(name=name, title=inv['app'])
    java = {'M2cFunctions': functions_class()} if uses_dw(work / 'camel/src/main/resources') else {}   # only when a transformation needs it
    return {'.camel.json': json.dumps(meta, ensure_ascii=False, indent=2) + '\n', '.gitignore': read('.gitignore'),
            'src/main/resources/application.properties': read('src/main/resources/application.properties').rstrip() + '\n' + (HERE / 'templates/migration.properties').read_text(encoding='utf-8').replace('__APP__', name),
            **({'src/main/resources/routes/api.camel.yaml': (HERE / 'templates/api.camel.yaml').read_text(encoding='utf-8')} if contract else {}),
            **{f'src/main/java/m2c/{n}.java': t for n, t in java.items()}}


def platform(work): return load_json(work / 'analysis/dependencies.json')['quarkus']


def write_pom(work):
    app = work / 'camel'; xml, bad = gen.generate(app, platform(work)); (app / 'pom.xml').write_text(xml, encoding='utf-8', newline='\n'); return bad


def pom(work): gate(write_pom(work), f"{work / 'camel/pom.xml'} generated")


def init(work):
    inv, dep = load_json(work / 'analysis/inventory.json'), load_json(work / 'analysis/dependencies.json'); app = work / 'camel'; n = 0
    for p, t in start(work, inv, dep).items():
        f = app / p
        if f.exists(): continue
        f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t, encoding='utf-8'); n += 1
    for d in ('routes', 'mapping'): (app / 'src/main/resources' / d).mkdir(parents=True, exist_ok=True)
    if (work / 'contract/openapi.yaml').exists(): shutil.copyfile(work / 'contract/openapi.yaml', app / 'src/main/resources/openapi.yaml')
    write_pom(work); print(f'{n} file(s) created in {app}, from the blank template')
    libs = [r['name'] for r in dep['rows'] if r['what'] == 'Java library']
    if libs: print('libraries of the Mule project, to declare in .camel.json only if a route needs them: ' + ', '.join(libs)); print('flows to write: ' + ', '.join(f['name'] for f in inv['flows'])); print('reusable parts: camel-examples/scripts/find.py for ' + str(work))


def check_routes(app, cat):
    """What can be said of the routes alone; also run on every example by evals/run.py."""
    res = app / 'src/main/resources'; bad = []; routes = list((res / 'routes').glob('*.camel.yaml')); text = ''.join(f.read_text(encoding='utf-8') for f in routes); ids = set()
    def entries(n):
        if isinstance(n, list): [entries(x) for x in n]
        if not isinstance(n, dict): return
        f = n.get('from')
        if isinstance(f, dict): ids.add((f.get('parameters') or {}).get('name') if f.get('uri') == 'direct' else str(f.get('uri', '')).partition('direct:')[2].split('?')[0])
        [entries(v) for v in n.values()]
    for f in routes: entries(load_yaml(f))
    bad += [f'{f.name}: only routes/*.camel.yaml is loaded, rename it' for f in (res / 'routes').glob('*.y*ml') if f not in routes]
    if not routes: bad.append('no route in src/main/resources/routes')
    seen, confs, used = {}, set(), set()   # three mistakes that only show at startup, or never
    def steps(n, f):
        if isinstance(n, list): [steps(x, f) for x in n]
        if not isinstance(n, dict): return
        for k, v in n.items():
            if k == 'routeConfiguration' and isinstance(v, dict) and v.get('id'): confs.add(v['id'])
            if k == 'routeConfigurationId' and isinstance(v, str): used.update(x.strip() for x in v.split(','))
            if k == 'id' and isinstance(v, str): seen.setdefault(v, []).append(f)
            e = (v if isinstance(v, str) else v.get('expression') if isinstance(v, dict) else None) if k == 'simple' else None
            bare = re.sub(r"\$\{[^}]*}|'[^']*'", '', e) if isinstance(e, str) else ''
            if '(' in bare and '&&' in bare and '||' in bare: bad.append(f'{f}: simple does not accept && and || mixed with parentheses, use two nested choices: {e[:60]}')
            u = (v if isinstance(v, str) else v.get('uri') if isinstance(v, dict) else None) if k == 'toD' else None
            if isinstance(u, str) and u.startswith('{{') and '${' not in u: bad.append(f'{f}: toD {u[:40]}: use to, with toD the options of the http component are lost')
            if k != 'rest': steps(v, f)   # the id of a REST operation may be the one of its route
    for f in routes: steps(load_yaml(f), f.name)
    bad += [f'step id {k} is used {len(v)} times ({", ".join(sorted(set(v)))}): startup fails' for k, v in seen.items() if len(v) > 1]
    if used: bad += [f'routeConfiguration {c}: no route names it in routeConfigurationId, it does nothing' for c in sorted(confs - used)]
    uris, names = gen.uses(app)
    for u in set(uris):
        m = re.match(r'(jsonata|xslt-saxon|xslt|xj|json-validator|validator):(?:classpath:)?([^?]+)', u); file = res / m[2] if m and '$' not in m[2] and m[2] != 'identity' else None
        if file and not file.exists(): bad.append(f'{m[1]}: {m[2]} is missing')
        if u.startswith('jsonata:') and file and file.exists() and 'frameBinding' not in u and '$dw' in file.read_text(encoding='utf-8'): bad.append(f'{m[2]} calls $dw… without frameBinding=#dw')
        if u.startswith('jsonata:') and 'inputType=JsonString' not in u: bad.append(f'{u.split("?")[0]}: add inputType=JsonString&outputType=JsonString, otherwise a text body is not read')
        m = re.match(r'direct:([^?]+)', u)
        if m and m[1] not in ids and '$' not in m[1]: bad.append(f'direct:{m[1]} has no route')
    return bad + [f'{n}: not in the Camel Quarkus catalogue' for n in gen.components(app, cat)[1]], names, text, len(routes)


def contract_first(res, work):
    """Camel serves the contract itself: rest openApi finds the operation and validates the request. No route nor class does it by hand."""
    docs = [n for f in sorted((res / 'routes').glob('*.camel.yaml')) for n in load_yaml(f) or [] if isinstance(n, dict)]; bad = []
    if not any('openApi' in (n.get('rest') or {}) for n in docs): bad.append('no rest openApi: the contract is served by Camel, see templates/api.camel.yaml')
    if not any((n.get('restConfiguration') or {}).get('clientRequestValidation') in (True, 'true') for n in docs): bad.append('restConfiguration: clientRequestValidation must be true')
    if (res / 'openapi.yaml').read_bytes() != (work / 'contract/openapi.yaml').read_bytes(): bad.append('openapi.yaml is not the contract of the migration')
    return bad


def check(work):
    inv = load_json(work / 'analysis/inventory.json'); app = work / 'camel'; res = app / 'src/main/resources'; cat = load_json(PLUGIN / 'catalog/camel-quarkus.json')['entries']
    bad, cited, text, n = check_routes(app, cat); props = res / 'application.properties'
    if {'http', 'https'} & set(cited) and not re.search(r'automaticRetriesDisabled\s*=\s*true', props.read_text(encoding='utf-8')): bad.append('http: camel.component.http.automaticRetriesDisabled=true is missing (double call on 503)')
    xml, pom_bad = gen.generate(app, platform(work), cat); bad += [b for b in pom_bad if b not in bad]
    if (work / 'contract/openapi.yaml').exists(): bad += contract_first(res, work)
    if (app / 'pom.xml').read_text(encoding='utf-8') != xml: bad.append('pom.xml is not the generated one: run scaffold.py pom (libraries go into .camel.json)')
    java_bad, beans = check_java(work, text, cat); bad += java_bad
    trace = app / 'TRACE.md'; tr = trace_rows(trace.read_text(encoding='utf-8')) if trace.exists() else {}
    if (app / 'TRACE.yaml').exists(): bad.append('TRACE.yaml: the trace is a document, write TRACE.md and delete it')
    if trace.exists() and french(trace.read_text(encoding='utf-8')): bad.append('TRACE.md: write it in English')
    for f in inv['flows']:
        if f['name'] not in set(inv['unreachable']) and not tr.get(f['name']): bad.append(f"{f['name']} is not in TRACE.md (| `Mule flow` | Camel route, or a reason | remarks |)")
    for p in (app / 'src').rglob('*'):
        if p.is_file() and p.suffix in ('.yaml', '.properties', '.java', '.jsonata', '.xsl') and re.search(r'mulesoft|%dw|\$\{file::', p.read_text(encoding='utf-8')) and p.name != 'openapi.yaml': bad.append(f'{p.name}: Mule leftover')
    for l in props.read_text(encoding='utf-8').splitlines():
        if re.match(r'[^#=]*(password|secret|token|apikey)[^=]*=\s*[^$\s]', l, re.I): bad.append(f'plain-text secret: {l.split("=")[0]}')
    gate(bad, f'{n} route files, {len(inv["flows"])} flows traced, {beans} project Java class(es)')


def build(work):
    app = (work / 'camel').resolve(); bad = write_pom(work)
    if bad: gate(bad, '')
    r = host.maven(['clean', 'package', '-DskipTests'], app, 21); log = work / 'analysis/camel-build.log'; log.write_text(r.stdout + r.stderr, encoding='utf-8')
    if r.returncode: subprocess.run([sys.executable, str(PLUGIN / 'skills/capitalize/scripts/pitfalls.py'), 'match', str(log)]); gate([l[:300] for l in r.stdout.splitlines() if l.startswith('[ERROR]') and len(l) > 12][:5], '')
    out = work / 'dist/camel'; shutil.rmtree(out, ignore_errors=True); shutil.copytree(app / 'target/quarkus-app', out); gate([], f'{out} ready')


a = sys.argv
if __name__ != '__main__': a = []
elif len(a) < 3 or a[1] not in ('init', 'pom', 'check', 'build'): fail(__doc__)
if a: {'init': init, 'pom': pom, 'check': check, 'build': build}[a[1]](Path(a[2]))
