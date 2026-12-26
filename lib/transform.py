"""Run one side of a transformation in about a second: the original DataWeave (official CLI), or a chain of real Camel components.

The CLI (github.com/mulesoft/data-weave-cli, BSD-3) is not in this repository: bench.py setup downloads it into M2C_HOME.
Its version is newer than Mule's, so scripts run with the language level of Mule 4.9. On the 184 rules of functions.yaml it gives what Mule CE gives.
Known differences: CSV output (line ends, quotes) and the trailing zeros of numbers written in XML. Mule CE stays the reference.
"""
import json, os, platform, re, shutil, subprocess, sys, tempfile, xml.etree.ElementTree as ET
from pathlib import Path
import host
from m2c import PLUGIN, fail, save_json, load_json

DW, LEVEL = '2.12.3', '2.9'
DW_BUILDS = {'Windows': ('windows-x86_64', '9961e8bd0cfaa9131602dc756bfa8559731d3be96ed91b5c34c760c6193eb262'), 'Linux': ('linux-x86_64', 'e99fc66ca7922e7ba8a780ef24557fff3367ce129460e778d58ed05ae1b4950c'),
             'Darwin': ('macos-arm64', 'a75acfaf8947df06b33bef2a2039758c54fa24e88b30ca331afc5d21a64facce')}
RUNNER = host.HOME / 'transform-runner'
EXT = {'application/json': '.json', 'application/xml': '.xml', 'text/xml': '.xml', 'application/csv': '.csv', 'text/csv': '.csv', 'text/plain': '.txt', 'application/yaml': '.yaml', 'application/x-ndjson': '.ndjson', 'application/x-www-form-urlencoded': '.urlencoded'}


def dw_literal(v):
    """A JSON value as a DataWeave literal: in a DataWeave text, $ starts an interpolation."""
    return json.dumps(v).replace('$', '\\$')


def dw_available(): return platform.system() in DW_BUILDS and (platform.system() == 'Darwin') == (platform.machine().lower() in ('arm64', 'aarch64'))


def dw_source():
    name, sha = DW_BUILDS[platform.system()]; return f'https://github.com/mulesoft/data-weave-cli/releases/download/v{DW}/dw-cli-{DW}-{name}.zip', sha


def dw_exe(): return host.HOME / f'dw-{DW}/bin' / ('dw.exe' if os.name == 'nt' else 'dw')


def level_of(version):
    """DataWeave 2.x comes with Mule 4.x; the CLI knows no level above its own."""
    return f'2.{min(host.numbers(version)[1], int(LEVEL[2:]))}'


def output_of(script):
    """Declared output type of a script, None when it is not declared."""
    m = re.search(r'^\s*output\s+([\w.+/-]+)', script.split('\n---')[0], re.M); return {'json': 'application/json', 'xml': 'application/xml', 'csv': 'application/csv', 'java': 'application/java'}.get(m[1], m[1]) if m else None


def dataweave(script, inputs, root=None, level=LEVEL):
    """script: text. inputs: {name: value}, a value being JSON data or ('text', 'mime type'). root: folder of the imported modules."""
    if not dw_available(): fail('MuleSoft publishes no DataWeave CLI for this machine: compare with verify_transform.py --mule')
    if not dw_exe().exists(): fail('DataWeave CLI not found: run bench.py setup')
    script = re.sub(r'^(\s*)output\s+(application/)?java\b.*$', r'\1output application/json', script, count=1, flags=re.M)   # the CLI has no Java objects
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); (t / 'main.dwl').write_text(script, encoding='utf-8'); args = []
        for k, v in inputs.items():
            text, mime = v if isinstance(v, tuple) else (json.dumps(v, ensure_ascii=False), 'application/json'); f = t / (k + EXT.get(mime, '.json')); f.write_text(text, encoding='utf-8', newline=''); args += ['-i', f'{k}={f}']
        r = subprocess.run([str(dw_exe()), 'run', '-s', f'--language-level={level}', '--path=.', *args, '-f', str(t / 'main.dwl'), '-o', str(t / 'out')], cwd=root or t, env={**os.environ, 'DW_HOME': str(dw_exe().parents[1]), 'TZ': 'UTC', 'LANG': 'C.UTF-8'}, capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
        if r.returncode or not (t / 'out').exists(): return {'error': ' '.join(l for l in re.sub(r'\x1b\[\d+m', '', r.stdout + r.stderr).splitlines() if l.strip() and not l.startswith('WARNING') and 'Error while executing' not in l)[:600]}
        return {'value': (t / 'out').read_text(encoding='utf-8')}


def runner_sources():
    src = PLUGIN / 'bench/transform-runner'; java = (PLUGIN / 'skills/dataweave-to-jsonata/templates/M2cFunctions.java').read_text(encoding='utf-8')
    return {**{f.relative_to(src).as_posix(): f.read_text(encoding='utf-8') for f in [src / 'pom.xml', *(src / 'src').rglob('*.java')]}, 'src/main/java/m2c/M2cFunctions.java': 'package m2c;\n\n' + java}


def runner_ready(): return (RUNNER / 'target/classes/m2c/Run.class').exists() and all((RUNNER / p).is_file() and (RUNNER / p).read_text(encoding='utf-8') == t for p, t in runner_sources().items())


def runner_setup():
    shutil.rmtree(RUNNER, ignore_errors=True)
    for p, t in runner_sources().items(): f = RUNNER / p; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t, encoding='utf-8', newline='\n')
    r = host.maven(['-q', 'package'], RUNNER, 21)
    if r.returncode: shutil.rmtree(RUNNER / 'target', ignore_errors=True); fail('Camel transformation runner: ' + r.stdout[-1500:])


def camel(cases, resources):
    """cases: [{id, steps: [endpoint URI], input: text}]. resources: the project's src/main/resources, used as classpath."""
    if not runner_ready(): runner_setup()
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); save_json(t / 'in.json', cases); cp = os.pathsep.join([str(Path(resources).resolve()), str(RUNNER / 'target/classes'), str(RUNNER / 'target/lib') + os.sep + '*'])
        r = subprocess.run([str(host.java(21) / 'bin/java'), *(f'-D{k}={v}' for k, v in host.LOCALE.items()), '-cp', cp, 'm2c.Run', str(t / 'in.json'), str(t / 'out.json')], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if not (t / 'out.json').exists(): fail('Camel transformation runner: ' + r.stderr[-1500:])
        return {x['id']: x for x in load_json(t / 'out.json')}


def tree(e):
    """XML by its meaning: qualified names, attributes, text; blanks between elements and prefixes do not count."""
    kids = list(e); blank = lambda s: None if not s or kids and not s.strip() else s
    return e.tag, sorted(e.attrib.items()), blank(e.text), [(tree(k), blank(k.tail)) for k in kids]


def equal(a, b, same):
    """Two texts: as JSON, else as XML, else character by character."""
    try: return same(json.loads(a), json.loads(b))
    except (ValueError, TypeError): pass
    try: return tree(ET.fromstring(a.encode())) == tree(ET.fromstring(b.encode()))
    except ET.ParseError: return a == b
