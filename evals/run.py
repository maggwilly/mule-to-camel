#!/usr/bin/env python3
"""Self-check of the toolbox, without network or Mule. Run it after any change to a script, the catalogue or a card."""
import html, importlib.util, json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / 'lib'), str(ROOT / 'skills/dataweave-to-jsonata/scripts')]
from m2c import load_json, load_yaml, parse, mule_files
S, FX = ROOT / 'skills', ROOT / 'evals/fixtures'; fails, n = [], 0


def ok(name, cond, detail=''):
    global n; n += 1
    if not cond: fails.append(f'{name} {detail}')


def call(script, *args): return subprocess.run([sys.executable, str(S / script), *map(str, args)], capture_output=True, text=True, encoding='utf-8')


# slow commands that read only the toolbox start at once, two at a time; run() then takes their result
pool, early = ThreadPoolExecutor(2), {}


def ahead(script, *args): early[(script, *map(str, args))] = pool.submit(call, script, *args)


def run(code, script, *args):
    f = early.get((script, *map(str, args))); r = f.result() if f else call(script, *args)
    ok(f'{Path(script).name} code {code}', r.returncode == code, f'-> {r.returncode} {(r.stdout + r.stderr)[-500:]}'); return r.stdout + r.stderr


SEARCH = ((['multicast'], 'route-quote'), (['xj'], 'payment-file-iso20022'), (['ldap'], 'l'), (['csv', 'split'], 'camel.yaml'), (['idempotentconsumer', 'kafka'], 'route'))
import transform
CHAINS = ((S / 'dataweave-to-jsonata/evals/formats',), (S / 'dataweave-to-jsonata/evals/gaps', '--gaps')) if transform.dw_exe().exists() and transform.runner_ready() else ()
for x in CHAINS: ahead('dataweave-to-jsonata/scripts/verify_transform.py', *x)
for q, _ in SEARCH: ahead('camel-examples/scripts/find.py', 'search', *q)
tmp = Path(tempfile.mkdtemp()); w = tmp / 'sink'; app = FX / 'kitchen-sink'
try:
    run(0, 'capitalize/scripts/pitfalls.py', 'check'); run(0, 'camel-dependency-map/scripts/refresh_catalog.py')
    # analyse
    run(0, 'mule-inventory/scripts/inventory.py', app, w); inv = load_json(w / 'analysis/inventory.json')
    ok('dead flow found', inv['unreachable'] == ['dead'], inv['unreachable'])
    ok('parameters attached', not any(e['kind'] in ('db:sql', 'http:listener-connection') for e in inv['elements']))
    run(0, 'mule-flow-map/scripts/flow_map.py', w); br = {b['kind'] for b in load_json(w / 'analysis/branches.json')}
    ok('branches', {'parallel', 'loop', 'retry', 'validation', 'async', 'read'} <= br, br)
    run(0, 'mule-error-map/scripts/error_map.py', w); er = load_json(w / 'analysis/errors.json')['errors']; by = {e['type']: e for e in er}
    ok('error-mapping', 'APP:SLOW' in by, list(by)); ok('try catches', [h['kind'] for h in by.get('APP:BAD', {}).get('handlers', [])] == ['on-error-continue'], by.get('APP:BAD'))
    out = run(2, 'mule-log-map/scripts/log_map.py', app, w); ok('whole message flagged', 'whole message' in out, out)
    run(0, 'camel-dependency-map/scripts/map_dependencies.py', w); ext = load_json(w / 'analysis/dependencies.json')['extensions']
    ok('http, sql extensions', {'camel-quarkus-http', 'camel-quarkus-platform-http', 'camel-quarkus-sql'} <= set(ext), ext)
    # obligations
    run(0, 'test-case-design/scripts/obligations.py', 'list', w); (w / 'analysis/test-cases.yaml').write_text('servers: {b: {port: 1}}\ncases:\n- {id: TC-001, title: t, covers: ["main#nominal"], when: {method: GET, path: /x}, backend: [{server: b, method: GET, path: /a, respond: {status: 503}}], then: {status: 200, body: {a: 1}}}\n', encoding='utf-8')
    run(2, 'test-case-design/scripts/obligations.py', 'check', w); run(0, 'citrus-author/scripts/generate.py', w)
    # the contract of the work folder is read without --contract, parameters given by reference included
    cw = tmp / 'ref-w'; (cw / 'analysis').mkdir(parents=True); (cw / 'contract').mkdir(); [shutil.copyfile(w / 'analysis' / x, cw / 'analysis' / x) for x in ('inventory.json', 'branches.json', 'errors.json')]
    (cw / 'contract/openapi.yaml').write_text("paths: {/x: {get: {parameters: [{$ref: '#/components/parameters/K'}], responses: {'200': {}}}}}\ncomponents: {parameters: {K: {name: X-K, in: header, required: true}}}\n", encoding='utf-8')
    run(0, 'test-case-design/scripts/obligations.py', 'list', cw); ok('parameter by reference', 'contract:GET /x without X-K' in [o['id'] for o in load_json(cw / 'analysis/obligations.json')])
    t = load_yaml(w / 'tests/TC-001.citrus.yaml')['actions']; ok('fork', t[0]['http']['sendRequest']['fork'] is True); ok('Content-Type not enforced', 'contentType' not in t[-1]['http']['receiveResponse']['response'])
    ok('YAML only', {f.suffix for f in (w / 'tests').rglob('*') if f.is_file()} == {'.yaml'})
    ok('freeze refused without coverage', 'coverage: not covered' in run(2, 'baseline-freeze/scripts/freeze.py', 'lock', w))
    # hand-written case: required, then kept
    tc = w / 'analysis/test-cases.yaml'; tc.write_text(tc.read_text(encoding='utf-8') + '- {id: TC-900, title: m, covers: [x], manual: true}\n', encoding='utf-8')
    run(2, 'citrus-author/scripts/generate.py', w); (w / 'tests/TC-900.citrus.yaml').write_text('name: m\n', encoding='utf-8')
    run(0, 'citrus-author/scripts/generate.py', w); ok('manual case kept', (w / 'tests/TC-900.citrus.yaml').read_text(encoding='utf-8') == 'name: m\n')
    # adaptation CE
    run(0, 'mule-ce-adapt/scripts/adapt.py', app, w); ce = w / 'mule-ce'; xml = '\n'.join(f.read_text(encoding='utf-8') for f in mule_files(ce)); allt = xml + '\n'.join(f.read_text(encoding='utf-8') for f in (ce / 'src').rglob('*.dwl'))
    for bad in ('ee:', 'api-gateway', 'secure-properties', 'secure::'): ok(f'leftover {bad}', bad not in allt)
    for f in mule_files(ce): parse(f.read_bytes())
    ok('accents preserved', 'accentué' in allt); ok('two outputs', xml.count('variableName="orig"') == 1 and xml.count('<set-payload') == 2, xml); ok('source untouched', 'ee:transform' in (app / 'src/main/mule/main.xml').read_text(encoding='utf-8'))
    ok('Java 17', load_json(ce / 'mule-artifact.json').get('javaSpecificationVersions') == ['17'])
    # set-attributes has no CE equivalent: reported as a blocker, never worked around silently
    b = tmp / 'attr'; shutil.copytree(app, b); f = b / 'src/main/mule/main.xml'; f.write_text(f.read_text(encoding='utf-8').replace('</ee:set-payload>', '</ee:set-payload><ee:set-attributes><![CDATA[{}]]></ee:set-attributes>', 1), encoding='utf-8')
    # a fix decided by the person is applied again at each adaptation, and refused when its text is not found
    f0 = sorted((app / 'src/main/mule').glob('*.xml'))[0]; dw_ = tmp / 'fix-w'; (dw_ / 'analysis').mkdir(parents=True); end = '</mule>'
    dec = lambda b: (dw_ / 'analysis/decisions.yaml').write_text(json.dumps([{'id': 'x', 'kind': 'defect fixed', 'file': f'src/main/mule/{f0.name}', 'before': b, 'after': '<!-- fixed --></mule>', 'reason': 'r'}]), encoding='utf-8')
    dec(end); run(0, 'mule-ce-adapt/scripts/adapt.py', app, dw_); ok('decided fix applied', '<!-- fixed -->' in (dw_ / f'mule-ce/src/main/mule/{f0.name}').read_text(encoding='utf-8'))
    dec('not there'); run(2, 'mule-ce-adapt/scripts/adapt.py', app, dw_, '--force')
    ok('set-attributes blocks', 'set-attributes' in run(2, 'mule-ce-adapt/scripts/adapt.py', b, tmp / 'attr-w'))
    # RAML
    run(0, 'raml-to-openapi/scripts/convert.py', S / 'raml-to-openapi/evals/files/orders.raml', w / 'contract/openapi.yaml'); d = load_yaml(w / 'contract/openapi.yaml'); o = d['components']['schemas']['Order']
    ok('optional and nullable', 'note' not in o['required'] and 'nick' in o['required'] and o['properties']['nick']['nullable']); ok('yes/no', d['components']['schemas']['Status']['enum'] == ['yes', 'no', 'on'])
    ok('operationId', d['paths']['/orders/{orderId}']['get']['operationId'] == 'getOrdersByOrderId'); ok('trait', any(p['name'] == 'page' for p in d['paths']['/orders']['get']['parameters']))
    # projet Camel
    run(0, 'camel-project/scripts/scaffold.py', 'init', w); r = w / 'camel/src/main/resources/routes/r.camel.yaml'
    ok('HTTP retries disabled', 'automaticRetriesDisabled = true' in (r.parents[1] / 'application.properties').read_text(encoding='utf-8'))
    r.write_text('- route: {id: a, from: {uri: "direct:a", steps: [{to: "kafka:x"}, {to: "jsonata:jsonata/n.jsonata"}, {to: "direct:nowhere"}]}}\n', encoding='utf-8'); out = run(2, 'camel-project/scripts/scaffold.py', 'check', w)
    for x in ('pom.xml is not the generated one', 'inputType=JsonString', 'direct:nowhere', 'TRACE.md'): ok(f'check sees {x}', x in out, out)
    # new projects start from the blank template
    pom = (w / 'camel/pom.xml').read_text(encoding='utf-8'); ok('from blank', 'quarkus-camel-bom' in pom and 'camel-quarkus-observability-services' in pom and '<artifactId>kitchen-sink</artifactId>' in pom); parse(pom.encode())
    ok('single version', set(re.findall(r'<version>(3\.[\d.]+)</version>', pom)) == {load_json(w / 'analysis/dependencies.json')['quarkus']}, re.findall(r'<version>([^<]+)', pom))
    (r.parent / 'lost.yaml').write_text('[]', encoding='utf-8'); ok('ignored route file seen', 'lost.yaml: only' in run(2, 'camel-project/scripts/scaffold.py', 'check', w)); (r.parent / 'lost.yaml').unlink()
    # the POM generator gives back the POM of every example, and finds in the routes what each one needs
    sys.path.insert(0, str(S / 'camel-project/scripts')); import pom as g; cat = g.catalogue(); frame = (g.BLANK / 'pom.xml').read_text(encoding='utf-8')
    for p in sorted((S / 'camel-examples/examples').iterdir()):
        real = (p / 'pom.xml').read_text(encoding='utf-8'); d = [x for x in re.findall(r'<dependency>\s*<groupId>([^<]+)</groupId>\s*<artifactId>([^<]+)</artifactId>(?:\s*<version>([^<]+)</version>)?\s*</dependency>', real) if f'<artifactId>{x[1]}</artifactId>' not in frame]
        comps = [x[1][14:] for x in d if x[1].startswith(g.CQ)]; libs = [(a, b, v or None) for a, b, v in d if not b.startswith(g.CQ)]
        ok(f'POM of {p.name} regenerated', g.render(p.name, comps, libs, group='io.camelx.templates') == real)
        got = {*g.components(p, cat)[0], *g.declared(load_json(p / '.camel.json'))[0]}; ok(f'extensions of {p.name}', not set(comps) - got - {'jackson', 'jsonpath'} and not got - set(comps) - {'xml-jaxp'}, set(comps) ^ got)
    r.write_text('- route: {id: a, from: {uri: "direct:a", steps: [{to: "sql:select 1"}]}}\n', encoding='utf-8'); ok('driver missing', 'declare the driver' in run(2, 'camel-project/scripts/scaffold.py', 'pom', w))
    r.write_text('- routeConfiguration: {id: lost, onException: [{onException: {exception: [java.lang.Exception]}}]}\n- route: {id: a, routeConfigurationId: other, from: {uri: "direct:a", steps: [{log: {id: twice, message: x}}, {log: {id: twice, message: y}}, {filter: {simple: {expression: "(${body} == 1 && ${body} == 2) || ${body} == 3"}, steps: [{log: "z"}]}}]}}\n', encoding='utf-8'); out = run(2, 'camel-project/scripts/scaffold.py', 'check', w)
    for x in ('routeConfiguration lost: no route', 'step id twice is used 2 times', '&& and || mixed'): ok(f'check sees {x}', x in out, out)
    # examples: every project passes our own route checks; the search finds the right part
    sp = importlib.util.spec_from_file_location('scaffold', S / 'camel-project/scripts/scaffold.py'); sc = importlib.util.module_from_spec(sp); sp.loader.exec_module(sc)
    cat = load_json(ROOT / 'catalog/camel-quarkus.json')['entries']; exs = [p for p in (S / 'camel-examples/examples').iterdir() if p.is_dir()]; ok('examples present', len(exs) >= 28, len(exs))
    for p in exs: b = sc.check_routes(p, cat)[0]; ok(f'example {p.name}', not b and not list((p / 'src').rglob('*.java')), b)
    first = lambda *q: run(0, 'camel-examples/scripts/find.py', 'search', *q).split('\n')[0]
    for q, want in SEARCH: ok(f'search {q}', want in first(*q), first(*q))
    out = run(0, 'camel-examples/scripts/find.py', 'for', w); ok('parts for an application', all(x in out for x in ('core:scatter-gather', 'route-quote', 'db:select')), out)
    # Java is the last resort
    chk = lambda: run(2, 'camel-project/scripts/scaffold.py', 'check', w); jd = w / 'camel/src/main/java/m2c'; jy = w / 'camel/JAVA.yaml'
    ok('no function class without need', not (jd / 'M2cFunctions.java').exists())
    bean = 'package m2c;\n@Named("digit")\npublic class Digit { public String of(String s) { return s; } }\n'; (jd / 'Digit.java').write_text(bean, encoding='utf-8')
    ok('unjustified class refused', 'Digit.java: not justified' in chk())
    jy.write_text('Digit: {need: check digit with weights 7-3-1 of the partner, considered: {jsonata: unreadable and wrong above 15 digits}}\n', encoding='utf-8'); ok('unused bean refused', 'no route uses the bean digit' in chk())
    r.write_text('- route: {id: a, from: {uri: "direct:a", steps: [{to: "bean:digit"}]}}\n', encoding='utf-8'); ok('justified bean accepted', 'Digit' not in chk())
    (jd / 'Digit.java').write_text(bean.replace('return s;', 'java.net.http.HttpClient.newHttpClient(); return s;'), encoding='utf-8'); ok('bean doing HTTP refused', 'does the work of a component: use http' in chk())
    (jd / 'Digit.java').write_text(bean.replace('return s;', '\n'.join(['int x = 0;'] * 70) + 'return s;'), encoding='utf-8'); ok('large bean refused', 'without approvedBy' in chk())
    jy.write_text('Digit: {need: scoring class called by java invoke, from: mule}\n', encoding='utf-8'); ok('false Mule class refused', 'has no such class' in chk()); (jd / 'Digit.java').unlink(); jy.unlink()
    (jd / 'MuleError.java').write_text('package m2c;', encoding='utf-8'); ok('shared class protected', 'differs from its template' in chk())
    # the Mule CE follows the project, never a fixed version
    import host
    def proj(n, pom_, least, extra=''):
        d = tmp / 'ver' / n; (d / 'src/main/mule').mkdir(parents=True); (d / 'src/main/mule/a.xml').write_text('<mule xmlns="http://www.mulesoft.org/schema/mule/core"><flow name="f"/></mule>'); (d / 'pom.xml').write_text(pom_); (d / 'mule-artifact.json').write_text(json.dumps({'minMuleVersion': least, **({'javaSpecificationVersions': [extra]} if extra else {})})); return d
    PR = '<project xmlns="http://maven.apache.org/POM/4.0.0">{}</project>'; (tmp / 'ver').mkdir(); (tmp / 'ver/pom.xml').write_text(PR.format('<properties><app.runtime>4.6.9</app.runtime></properties>'))
    a1, a2, a3 = proj('own', PR.format('<properties><app.runtime>4.2.1</app.runtime></properties>'), '4.1.0'), proj('inherits', PR.format('<parent><relativePath>../pom.xml</relativePath></parent>'), '4.4.0', '17'), proj('later', PR.format(''), '4.99.0')
    ok('runtime of the POM', host.declared_mule(a1)[0] == '4.2.1'); ok('runtime of the parent POM', host.declared_mule(a2)[0] == '4.6.9'); ok('minimum version otherwise', host.declared_mule(a3) == ('4.99.0', 'minMuleVersion in mule-artifact.json'))
    for want, got in {'4.9.0': '4.9.0', '4.9.7': '4.9.0', '4.4.0-20230320': '4.4.0-20221024', '4.3.0': '4.3.0-20210119', '4.6.9': '4.6.3', '4.99.0': None}.items(): ok(f'Mule CE for {want}', host.ce_release(want) == got)
    ok('JDK of each version', [host.mule_java(v) for v in ('4.2.1', '4.4.0', '4.6.3', '4.9.0')] == [8, 8, 8, 17] and host.mule_java('4.6.3', a2) == 17)
    ok('chosen version shown', 'Mule CE 4.2.1 with JDK 8' in run(0, 'preflight/scripts/preflight.py', a1, tmp / 'ver-w')); ok('no such line refused', 'publishes no Mule CE' in run(2, 'preflight/scripts/preflight.py', a3, tmp / 'ver-w3')); ok('production version given', 'Mule CE 4.4.0 ' in run(0, 'preflight/scripts/preflight.py', a3, tmp / 'ver-w3', '--mule', '4.4.0'))
    # a custom connector becomes a standard element
    jl = FX / 'custom-logger'; jw = tmp / 'jl-w'; ok('json-logger known', 'fits the bench' in run(0, 'preflight/scripts/preflight.py', jl, jw)); run(0, 'mule-inventory/scripts/inventory.py', jl, jw); run(0, 'mule-ce-adapt/scripts/adapt.py', jl, jw)
    jx = (jw / 'mule-ce/src/main/mule/app.xml').read_text(encoding='utf-8'); jp = (jw / 'mule-ce/pom.xml').read_text(encoding='utf-8'); ok('custom logger replaced', 'json-logger' not in jx + jp and jx.count('<logger ') == 2 and '&quot;go&quot;' in jx); ok('scope content kept and adapted', '<set-payload' in jx and 'ee:' not in jx); ok('old build plugin raised', '<version>3.2.7' not in jp)
    ok('what is dropped is written', 'dropped: >content, tracePoint' in (jw / 'analysis/ce-adaptations.json').read_text(encoding='utf-8')); ok('log format free', 'layout is free' in run(0, 'mule-log-map/scripts/log_map.py', jl, jw) and load_json(jw / 'analysis/logs.json')['format'] == 'free')
    ac = tmp / 'acme'; shutil.copytree(jl, ac); f_ = ac / 'src/main/mule/app.xml'; f_.write_text(f_.read_text(encoding='utf-8').replace('mule/json-logger', 'mule/acme').replace('json-logger', 'acme'), encoding='utf-8'); aw = tmp / 'acme-w'; ok('unknown connector explained', 'replacements.yaml' in run(2, 'preflight/scripts/preflight.py', ac, aw))
    rule = {'id': 'acme', 'namespace': '.*/mule/acme', 'elements': {'config': 'remove', 'logger': '<set-variable variableName="log" value="{message}"/>', 'logger-scope': 'unwrap'}}; (aw / 'analysis/replacements.yaml').write_text(json.dumps([rule]), encoding='utf-8'); ok('project rule needs a reason', 'a reason is required' in run(1, 'mule-ce-adapt/scripts/adapt.py', ac, aw))
    (aw / 'analysis/replacements.yaml').write_text(json.dumps([{**rule, 'reason': 'private connector, source lost'}]), encoding='utf-8'); run(0, 'mule-ce-adapt/scripts/adapt.py', ac, aw); ok('project rule applied', 'variableName="log"' in (aw / 'mule-ce/src/main/mule/app.xml').read_text(encoding='utf-8'))
    # follow-up: input/ to output/, one project at a time, a report per stage, resume from state.json
    ws = tmp / 'ws'; st = lambda code, *x: run(code, 'migrate/scripts/state.py', *x, '--root', ws)
    for x in ('a', 'group/b'): shutil.copytree(app / 'src', ws / 'input' / x / 'src')
    ok('projects found at any depth', all(x in st(0, 'scan') for x in ('a ', 'b '))); ok('first project proposed', 'project  a' in st(0, 'next'))
    st(1, 'start', 'a', 'map'); st(0, 'start', 'a', 'preflight'); ok('one project at a time', 'one at a time' in st(1, 'start', 'b', 'preflight') and 'one at a time' in st(1, 'next', 'b'))
    src_ = (S / 'migrate/scripts/state.py').read_text(encoding='utf-8').rsplit('\nmain()', 1)[0]; ns = {'__file__': str(S / 'migrate/scripts/state.py')}; exec(compile(src_, 'state', 'exec'), ns); stages = ns['STEPS']
    def close(p, k):
        if k != 'preflight' or p != 'a': st(0, 'start', p, k)
        for e in stages[k][1]: f = ws / 'work' / p / e; f.parent.mkdir(parents=True, exist_ok=True); f.write_text({'.json': '{}', '.yaml': '{}'}.get(f.suffix, 'x')) if '.' in f.name or f.name == 'LOCK' else f.mkdir(exist_ok=True)
        md = ws / f'steps/{p}/{k}.md'
        if k == 'preflight' and p == 'a': ok('empty report refused', 'fill in Done, Worked around, Remarks' in st(1, 'done', p, k))
        md.write_text(re.sub(r'<!-- (what|doubts).*?-->', 'None', md.read_text(encoding='utf-8')), encoding='utf-8')
        if k == 'parity':
            (ws / 'work' / p / 'REPORT.md').write_text('# Report\n\nAll green.\n'); c = ws / 'work' / p / 'runs/1-camel/result.json'; c.parent.mkdir(parents=True, exist_ok=True); c.write_text('{"cases": {"TC-001": "passed", "TC-002": "failed"}}'); ok('red case not explained', 'TC-002' in st(1, 'done', p, k)); c.write_text('{"cases": {"TC-001": "passed"}}')
        st(0, 'done', p, k)
        if stages[k][2]: ok(f'{k}: approved automatically', 'approved automatically (standard)' in md.read_text(encoding='utf-8'))
    for k in stages: close('a', k)
    ok('not examined is not standard', '| b | not examined |' in (ws / 'output/REPORT.md').read_text(encoding='utf-8'))
    ok('delivered under the same name', (ws / 'output/a/pom.xml').exists()); ok('standard in the final reports', '**Standard.**' in (ws / 'output/a/REPORT.md').read_text(encoding='utf-8') and '| a | standard | finished | 1 of 1 green |' in (ws / 'output/REPORT.md').read_text(encoding='utf-8')); st(1, 'approve', 'a', '--by', 'someone'); ok('one report per stage', {f.stem for f in (ws / 'steps/a').iterdir()} == set(stages))
    ok('then the next project', 'project  b' in st(0, 'next')); st(0, 'start', 'b', 'preflight'); st(0, 'block', 'b', '--reason', 'needs an Enterprise batch module'); ok('blocked is written', 'locked: needs an Enterprise' in (ws / 'steps/b/preflight.md').read_text(encoding='utf-8')); ok('queue finished', 'nothing left' in st(3, 'next')); st(0, 'unblock', 'b'); ok('resumed', 'started' in st(0, 'next'))
    wa = ws / 'work/a'; (wa / 'REPORT.md').write_text('# Rapport\n\nLes tests sont verts sur Camel et le projet est livré dans le dossier.', encoding='utf-8'); ok('French report refused', 'write in English: REPORT.md' in st(1, 'redeliver', 'a')); (wa / 'REPORT.md').write_text('# Report\n\nAll green.', encoding='utf-8'); st(0, 'redeliver', 'a')
    ok('documents delivered again, approval kept', 'All green' in (ws / 'output/a/REPORT.md').read_text(encoding='utf-8') and 'finished' in st(0, 'show', 'a')); (wa / 'camel/pom.xml').write_text('changed'); ok('code is not redelivered', 'not only documents' in st(1, 'redeliver', 'a')); (wa / 'camel/pom.xml').write_text('x')
    # publication: only what is entirely right leaves, and what was sent is read back
    fr = tmp / 'rmia'; fr.mkdir(); os.environ.update(M2C_RMIA=str(FX / 'fake_rmia.py'), FAKE_RMIA=str(fr)); pb = lambda code, *x: run(code, 'rmia-publish/scripts/publish.py', *x, '--root', ws); oa = ws / 'output/a'
    lk = ws / 'work/a/baseline/LOCK'; ok('no publication without intact tests', 'frozen tests' in pb(1, 'push', 'a')); lk.unlink(); sys.path.insert(0, str(S / 'baseline-freeze/scripts')); import freeze; lk.write_text(json.dumps({'files': freeze.hashes(ws / 'work/a')})); ok('unfinished not published', 'not finished' in pb(1, 'push', 'b'))
    (fr / 'signed-out').touch(); ok('sign-in asked', 'rmia login' in pb(3, 'push', '--all')); (fr / 'signed-out').unlink(); (oa / 'application.properties').write_text('%env-prod.db.password = hunter2\n'); ok('secret and changed delivery refused', all(x in pb(1, 'check', 'a') for x in ('in clear', 'changed since'))); (oa / 'application.properties').unlink()
    ok('dry run changes nothing', 'would be created' in pb(0, 'push', 'a', '--dry-run') and not list(fr.glob('projects/*'))); ok('published and read back', 'validated by the platform' in pb(0, 'push', 'a') and not (fr / 'projects/a/README.md').exists()); ok('destination in the final report', '| yes, DEMO |' in (ws / 'output/REPORT.md').read_text(encoding='utf-8')); ok('nothing twice', 'nothing to send' in pb(0, 'push', '--all'))
    (fr / 'projects/a/new.txt').write_text('by hand'); ok('change on the platform respected', 'changed on the platform' in pb(1, 'push', 'a')); (fr / 'projects/a/new.txt').unlink(); (fr / 'invalid').touch(); ok('errors of the platform shown', 'REPORTS ERRORS' in pb(2, 'push', 'a')); sj = load_json(ws / 'state.json'); sj['projects']['a'].pop('published'); (ws / 'state.json').write_text(json.dumps(sj)); (fr / 'projects/a/x').write_text('other'); ok('name of another project respected', 'did not send' in pb(1, 'push', 'a'))
    # non-standard: found by a script or by an agent, waits for a person, holds nobody
    shutil.copytree(app / 'src', ws / 'input/c/src'); st(0, 'scan'); (ws / 'work/b/analysis').mkdir(parents=True, exist_ok=True); (ws / 'work/b/analysis/preflight.json').write_text('{"verdict": "review", "reasons": ["batch: Enterprise"]}'); md = ws / 'steps/b/preflight.md'; md.write_text(re.sub(r'<!-- (what|doubts).*?-->', 'None', md.read_text(encoding='utf-8')), encoding='utf-8')
    ok('found by the script', 'preflight, out-of-bench: batch: Enterprise - WAITING' in st(0, 'done', 'b', 'preflight') + st(0, 'show', 'b')); ok('the queue goes on', 'project  c' in st(0, 'next')); st(0, 'start', 'c', 'preflight'); ok('no stage without the person', 'waiting for a person' in st(1, 'start', 'b', 'inventory'))
    st(1, 'classify', 'c', '--criterion', 'nonsense', '--reason', 'a long enough reason to be read'); st(1, 'classify', 'c', '--criterion', 'harmful-original', '--reason', 'short'); st(0, 'classify', 'c', '--criterion', 'harmful-original', '--reason', 'the customer is charged twice when the ledger times out', '--now'); ok('a person is awaited', 'without a person: b, c' in st(3, 'next')); ok('stage held', 'waits for a person' in st(1, 'done', 'c', 'preflight'))
    rep = (ws / 'output/REPORT.md').read_text(encoding='utf-8'); ok('in the final report only', all(x in rep for x in ('| b | non-standard |', '| c | non-standard |', '| preflight | harmful-original | the customer is charged twice', '### b', '**waiting for a person**')) and '### a' not in rep, rep)
    st(1, 'approve', 'c', '--by', 'automatic'); st(0, 'approve', 'c', '--by', 'someone'); ok('accepted, takes its turn again', 'project  c' in st(0, 'next') and 'accepted by someone' in (ws / 'output/REPORT.md').read_text(encoding='utf-8')); ok('one in progress, the other follows', 'c: in progress' in st(0, 'show', 'c') and 'b: to resume' in st(0, 'approve', 'b', '--by', 'someone') and 'project  c' in st(0, 'next')); st(0, 'block', 'c', '--reason', 'end of this part of the test')
    st(0, 'block', 'b', '--reason', 'needs an Enterprise batch module'); st(0, 'start', 'a', 'translate'); ok('following stages to redo', 'To redo' in (ws / 'steps/a/parity.md').read_text(encoding='utf-8'))
    ok('state file', set(load_json(ws / 'state.json')['projects']) == {'a', 'b', 'c'})
    sys.path.insert(0, str(S / 'migrate/scripts')); import criteria; an = tmp / 'crit/analysis'; an.mkdir(parents=True); w_ = an.parent
    def put(n_, t_): (an / n_).write_text(t_, encoding='utf-8')
    ids_ = lambda k: [c_ for c_, _ in criteria.detect(w_, k)]
    put('dependencies.json', json.dumps({'rows': [{'name': 'api-gateway:autodiscovery', 'type': 'workaround'}, {'name': 'acme:sign', 'type': 'workaround', 'note': 'x'}, {'name': 'http:request', 'type': 'direct'}]})); ok('usual workaround is standard', ids_('map') == ['unusual-workaround'], ids_('map'))
    put('decisions.yaml', '- {id: a, kind: workaround accepted}\n- {id: b, kind: defect fixed, reason: r}'); put('replacements.yaml', '- {id: log, logs: free, reason: r}\n- {id: crypt, reason: r}'); ok('replacement and fix seen', ids_('adapt') == ['custom-connector', 'defect-fixed'], ids_('adapt'))
    put('obligations.json', json.dumps([{}] * 8)); put('test-cases.yaml', 'waived: [{}, {}]'); ok('quarter waived accepted', ids_('cases') == []); put('test-cases.yaml', 'waived: [{}, {}, {}]'); ok('more is not', ids_('cases') == ['many-waivers'])
    put('transformations.json', json.dumps([{'name': 'x', 'jsonata': 'x.jsonata'}, {'dwl': 'y.dwl', 'via': 'java', 'reason': 'r'}])); ok('unproven transformation seen', ids_('translate') == ['unproven-transformation'])
    ok('criteria file', all(c_['found'] in ('script', 'agent') and c_['stage'] in (*stages, 'any') and len(c_['when']) > 20 for c_ in criteria.RULES['criteria']) and len(criteria.IDS) == len(criteria.RULES['criteria']))
    # well-formed skills, existing references
    for d_ in sorted(p for p in S.iterdir() if p.is_dir()):
        f = d_ / 'SKILL.md'; ok(f'{d_.name}/SKILL.md', f.exists())
        if not f.exists(): continue
        t = f.read_text(encoding='utf-8'); m = re.match(r'---\nname: (\S+)\ndescription: (.+)\n---\n', t); ok(f'{d_.name} frontmatter', m and m[1] == d_.name and len(m[2]) <= 1024)
        for x in re.findall(r'\$\{CLAUDE_SKILL_DIR\}/(scripts/\w+\.py)', t) + re.findall(r'`(references/[\w.-]+)`', t): ok(f'{d_.name} quotes {x}', (d_ / x).exists())
    # agents: valid header, existing skills, separation of roles
    ag = {}
    for f in sorted((ROOT / 'agents').glob('*.md')):
        t = f.read_text(encoding='utf-8'); m = re.match(r'---\n(.*?)\n---\n', t, re.S); (tmp / 'h.yaml').write_text(m[1] if m else '', encoding='utf-8'); h = load_yaml(tmp / 'h.yaml') or {}; ag[f.stem] = h
        ok(f'agent {f.stem} header', h.get('name') == f.stem and 0 < len(h.get('description', '')) <= 1024); ok(f'agent {f.stem} skills', h.get('skills') and all((S / x).is_dir() for x in h['skills']), h.get('skills'))
        for x in re.findall(r'\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+\.\w+)', t): ok(f'agent {f.stem} quotes {x}', (ROOT / x).exists())
    ok('the judge cannot write', 'parity-judge' in ag and not {'Write', 'Edit'} & set(ag['parity-judge']['tools'].split(', ')))
    lead = (S / 'migrate/SKILL.md').read_text(encoding='utf-8'); ok('every agent has a stage', all(re.search(rf'\| [^|]*{x}[^|]* \|', lead) for x in ag), list(ag)); ok('six agents', len(ag) == 6)
    used = {x for h in ag.values() for x in h['skills']} | {'migrate', 'capitalize', 'rmia-publish'}; ok('every skill has an owner', used == {p.name for p in S.iterdir() if p.is_dir()}, {p.name for p in S.iterdir() if p.is_dir()} ^ used)
    # the toolbox is written in English
    for f in [p for d_ in ('skills', 'agents', 'lib', 'catalog', 'knowledge', 'bench', '.claude-plugin') for p in (ROOT / d_).rglob('*') if p.suffix not in ('.pyc', '.png', '.p12', '.cer') and not re.search(r'camel-examples.(examples|docs|fixtures|upstream)|templates.blank', str(p)) and p.is_file()]:
        t = re.sub(r'(?m)^FRENCH = .*$', '', f.read_text(encoding='utf-8')); fr = re.findall(r"\b(?:une|les|dans|avec|pour|aucune?|n'est|doit|qui|sont|fichier|erreur)\b", t); ok(f'{f.relative_to(ROOT).as_posix()} in English', len(fr) == 0, fr[:4])
    from m2c import french, trace_rows
    ok('French document seen', french('# Résultat\n\nLes tests passent sur Camel et les routes sont dans le dossier.') and french('# Result\n\nAll green.\n\nLe projet est livré avec les tests, pour la personne.')); ok('English document accepted', not french('The tests pass on Camel. The message `les tests sont dans le dossier` stays, as does "une erreur est survenue dans le système".'))
    for f in [ROOT / 'README.md', *(p for p in (ROOT / 'docs').rglob('*') if p.suffix in ('.md', '.html', '.drawio'))]:
        t = re.sub(r'<(style|script).*?</\1>', ' ', f.read_text(encoding='utf-8'), flags=re.S); t = re.sub(r'<[^>]*>', ' ', html.unescape(' \n\n'.join(re.findall(r'value="([^"]*)"', t)) if f.suffix == '.drawio' else t)); ok(f'{f.relative_to(ROOT).as_posix()} in English', not french(t) and not re.search(r"\b(?:une|les|dans|avec|qui|sont|étape|projet|porte)\b", t, re.I), re.findall(r"\b(?:une|les|dans|avec|qui|sont|étape|projet|porte)\b", t, re.I)[:5])
    for x in re.findall(r'\]\((architecture/[^)]+)\)', (ROOT / 'docs/architecture.md').read_text(encoding='utf-8')): ok(f'docs/{x}', (ROOT / 'docs' / x).exists())
    ok('trace read', trace_rows('| Mule flow | Camel route |\n|---|---|\n| `get:\\a\\(id):c` | `x`, y | None |') == {'get:\\a\\(id):c': '`x`, y'})
    # transformation tools; the six format chains run only where bench.py setup has been done
    from verify_functions import same
    pom = (ROOT / 'bench/transform-runner/pom.xml').read_text(encoding='utf-8'); cv = load_json(ROOT / 'catalog/camel-quarkus.json')['camel']; ok('transformation runner on the catalogue version', f'<camel.version>{cv}<' in pom, cv)
    ok('output type', [transform.output_of(x) for x in ('%dw 2.0\noutput application/csv header=true\n---\n1', 'payload', '%dw 2.0\noutput json\n---\n1')] == ['application/csv', None, 'application/json'])
    ok('dollar escaped in a DataWeave literal', transform.dw_literal({'a': 'c/$1'}) == '{"a": "c/\\$1"}', transform.dw_literal({'a': 'c/$1'}))
    ok('XML compared by meaning', transform.equal('<a:x xmlns:a="u" p="1" q="2">\n <b/>\n</a:x>', '<z:x xmlns:z="u" q="2" p="1"><b></b></z:x>', same) and not transform.equal('<a>1</a>', '<a>1.0</a>', same) and not transform.equal('a\n', 'a\r\n', same))
    for x in CHAINS: run(0, 'dataweave-to-jsonata/scripts/verify_transform.py', *x)
    if not CHAINS: print('format chains not run: bench.py setup')
    ids = [x['fn'] for x in load_yaml(S / 'dataweave-to-jsonata/references/functions.yaml')['rules']]; ok('unique DataWeave rules', len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1])
finally: pool.shutdown(); shutil.rmtree(tmp, ignore_errors=True)
for f in fails: print('- ' + f)
print(f'{n - len(fails)} checks passed out of {n}'); sys.exit(1 if fails else 0)
