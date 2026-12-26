"""Generate pom.xml and .camel.json of a Camel Quarkus project, the way the examples do (their pom.js).

A POM is never written by hand: it is  observability + components + libraries + yaml-dsl + image,  without a version except
for a library that the platform does not manage. The frame (classes for Java 17, the JDK the builder of RMIA Platform has; fast-jar, Jib, reproducible build) is templates/blank/pom.xml.
  components   read from the routes: schemes, formats, languages, EIPs that need an extension
  .camel.json  "dependencies": what the routes cannot show, as "camel:<extension>" or "mvn:<group>:<artifact>[:<version>]"
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import PLUGIN, load_json, load_yaml

BLANK = Path(__file__).resolve().parents[1] / 'templates/blank'
CQ = 'camel-quarkus-'
ALWAYS = {'core', 'yaml-dsl', 'opentelemetry2', 'micrometer', 'observability-services'}   # in the frame, or pulled in by everything
LANGUAGES = {'jsonpath', 'xpath', 'groovy', 'jq', 'xquery', 'jslt', 'mvel', 'ognl', 'xtokenize', 'python', 'wasm'}
EIPS = {'circuitBreaker': 'microprofile-fault-tolerance', 'bean': 'bean'}
JSON = {'Jackson': 'jackson', 'Gson': 'gson', 'Jsonb': 'jsonb', 'Johnzon': 'johnzon', 'Fastjson': 'fastjson'}
# What the shared classes compile against.
JAVA = {'M2cFunctions': ['jsonata']}


def catalogue(): return load_json(PLUGIN / 'catalog/camel-quarkus.json')['entries']


def uses(app):
    """Everything the routes name: endpoint addresses, and components, formats and languages, in reading order."""
    uris, names = [], []
    def endpoint(uri, params=None):
        if not isinstance(uri, str): return
        uris.append(uri + ''.join(('&' if '?' in uri or i else '?') + f'{k}={v}' for i, (k, v) in enumerate((params or {}).items())))
        m = re.match(r'\s*([a-z][a-z0-9+.-]*)(?=[:?]|$)', uri)
        if m: names.append(m[1])
        elif re.match(r'\s*(\{\{|\$\{)', uri): names.append('http')   # address known at run time: in practice an HTTP one
    def walk(n):
        if isinstance(n, list): [walk(x) for x in n]
        if not isinstance(n, dict): return
        if 'uri' in n: endpoint(n['uri'], n.get('parameters'))
        for k, v in n.items():
            if k in ('to', 'toD', 'from', 'wireTap', 'enrich', 'pollEnrich') and isinstance(v, str): endpoint(v)
            if k in ('marshal', 'unmarshal') and isinstance(v, dict): names.extend(JSON.get((v[f] or {}).get('library', 'Jackson'), 'jackson') if f == 'json' else f for f in v if f not in ('id', 'description', 'note'))
            if k in LANGUAGES and k != 'python' and isinstance(v, (str, dict)): names.append(k)
            if k == 'scriptLanguage' and v in LANGUAGES: names.append(v)
            if k in EIPS and isinstance(v, dict): names.append(EIPS[k])
            if k == 'rest': names.extend(['rest', 'platform-http', *(['rest-openapi'] if isinstance(v, dict) and 'openApi' in v else [])])
            if k == 'restConfiguration' and isinstance(v, dict) and v.get('clientRequestValidation') in (True, 'true'): names.append('openapi-validator')   # without it only headers and types are checked, not the body
            if k != 'parameters': walk(v)   # an option may be called "from" or "bean"
    for f in sorted((app / 'src/main/resources/routes').glob('*.camel.yaml')): walk(load_yaml(f))
    if any(re.match(r'xj:(?!(classpath:)?identity)', u) for u in uris): names.append('xslt-saxon')   # xj with a sheet of its own
    if {'xpath', 'stax', 'xtokenize'} & set(names): names.append('xml-jaxp')   # text to DOM or StAX: without it the failure comes at run time
    return uris, list(dict.fromkeys(names))


def components(app, cat):
    """(extensions the project needs, names absent from the catalogue)."""
    unknown, out = [], []
    names = uses(app)[1] + [c for n, cs in JAVA.items() if (app / f'src/main/java/m2c/{n}.java').exists() for c in cs]
    for n in names:
        e = cat.get(n) or next((v for v in cat.values() if v['artifact'] == CQ + n), None)
        if not e: unknown.append(n)
        else: out.append(e['artifact'][len(CQ):])
    return [c for c in dict.fromkeys(out) if c not in ALWAYS], unknown


def declared(meta):
    """(extensions, [(group, artifact, version or None)]) of .camel.json, without what the frame already holds."""
    frame = (BLANK / 'pom.xml').read_text(encoding='utf-8'); camel, libs = [], []
    for d in meta.get('dependencies', []):
        kind, _, rest = d.partition(':')
        if kind == 'camel' and rest not in ALWAYS: camel.append(rest)
        elif kind == 'mvn':
            g, a, *v = rest.split(':')
            if f'<artifactId>{a}</artifactId>' not in frame: libs.append((g, a, v[0] if v else None))
    return camel, libs


def dependency(g, a, v=None):
    return f'    <dependency>\n      <groupId>{g}</groupId>\n      <artifactId>{a}</artifactId>\n' + (f'      <version>{v}</version>\n' if v else '') + '    </dependency>\n'


def render(name, comps, libs, platform=None, group='migrated'):
    pom = (BLANK / 'pom.xml').read_text(encoding='utf-8'); q = 'org.apache.camel.quarkus'
    mark = dependency(q, CQ + 'yaml-dsl'); assert mark in pom, 'templates/blank/pom.xml no longer has the expected form'
    pom = pom.replace(mark, ''.join(dependency(q, CQ + c) for c in comps) + ''.join(dependency(*x) for x in libs) + mark)
    pom = pom.replace('<artifactId>blank</artifactId>', f'<artifactId>{name}</artifactId>', 1).replace('<groupId>io.camelx.templates</groupId>', f'<groupId>{group}</groupId>', 1)
    return pom.replace(re.search(r'<artifactId>quarkus-camel-bom</artifactId>\s*<version>([^<]+)', pom)[1], platform) if platform else pom


def generate(app, platform, cat=None):
    """The POM this project should have, and what stops it from being right."""
    meta = load_json(app / '.camel.json'); cat = cat or catalogue(); comps, unknown = components(app, cat); more, libs = declared(meta)
    bad = [f'{n}: not in the Camel Quarkus catalogue' for n in unknown]
    if {'sql', 'jdbc'} & {*comps, *more} and not any(a.startswith(('quarkus-jdbc-', 'quarkus-agroal')) for _, a, _ in libs): bad.append('sql: declare the driver in .camel.json, for example "mvn:io.quarkus:quarkus-jdbc-postgresql"')
    return render(meta['name'], list(dict.fromkeys(comps + more)), libs, platform), bad
