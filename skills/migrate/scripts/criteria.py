"""The non-standard criteria that files can prove. The others are the judgement of an agent (references/non-standard.yaml)."""
import re
from pathlib import Path
from m2c import load_json, load_yaml

RULES = load_yaml(Path(__file__).resolve().parents[1] / 'references/non-standard.yaml')
IDS = {c['id'] for c in RULES['criteria']}


def preflight(a):
    d = load_json(a / 'preflight.json', {})
    if d.get('verdict', 'ce') != 'ce': yield 'out-of-bench', '; '.join(d.get('reasons') or [d['verdict']])[:300]


def adapt(a):
    f = a / 'replacements.yaml'; own = (load_yaml(f) or {}) if f.exists() else {}; own = own.get('replacements', own) if isinstance(own, dict) else own
    for r in own if isinstance(own, list) else []:
        if r.get('logs') != 'free': yield 'custom-connector', f"{r.get('id')} is replaced: {r.get('reason') or 'no reason given'}"
    for d in (load_yaml(a / 'decisions.yaml') or []) if (a / 'decisions.yaml').exists() else []:
        if d.get('kind') == 'defect fixed': yield 'defect-fixed', f"{d.get('id')}: {d.get('reason')}"


def map_(a):
    for r in load_json(a / 'dependencies.json', {}).get('rows', []):
        if r.get('type') == 'workaround' and not any(re.fullmatch(x, r['name'], re.I) for x in RULES['standardWorkarounds']): yield 'unusual-workaround', f"{r['name']}: {r.get('note') or 'no Camel equivalent'}"


def cases(a):
    n, w = len(load_json(a / 'obligations.json', [])), len((load_yaml(a / 'test-cases.yaml') or {}).get('waived') or [])
    if n and w / n > RULES['maxWaived']: yield 'many-waivers', f'{w} of {n} obligations have no test'


def translate(a):
    for t in load_json(a / 'transformations.json', []):
        if t.get('via') and t['via'] != 'error-answer': yield 'unproven-transformation', f"{t.get('name') or t.get('dwl')}: {t['via']}, {t.get('reason') or 'no reason given'}"


def parity(a):
    runs = sorted(a.parent.glob('runs/*-camel/result.json')); red = [k for k, v in load_json(runs[-1])['cases'].items() if v != 'passed'] if runs else []
    if red: yield 'red-on-camel', ', '.join(red)


def detect(work, stage):
    f = {'preflight': preflight, 'adapt': adapt, 'map': map_, 'cases': cases, 'translate': translate, 'parity': parity}.get(stage)
    return list(f(work / 'analysis')) if f else []
