#!/usr/bin/env python3
"""Read the JUnit reports of a run and give the verdict: collect.py <work/app> <mule|camel> <run folder>

Writes result.json. For Camel, compares with baseline/LOCK: a missing or skipped case is a failure.
"""
import re, sys, time
import xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib')); sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'baseline-freeze/scripts'))
from m2c import load_json, load_yaml, save_json, gate, fail
from freeze import hashes


def main():
    if len(sys.argv) != 4 or sys.argv[2] not in ('mule', 'camel'): fail(__doc__)
    work, target, run = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]); cases, why = {}, {}
    for f in run.rglob('TEST-*.xml'):
        for t in ET.parse(f).getroot().iter('testcase'):
            m = re.search(r'TC[-_]\d{3,}', f"{t.get('name')} {t.get('classname')}")
            if not m: continue
            bad = t.find('failure') if t.find('failure') is not None else t.find('error')
            cases[m[0].replace('_', '-')] = 'failed' if bad is not None else 'skipped' if t.find('skipped') is not None else 'passed'
            if bad is not None: why[m[0].replace('_', '-')] = (bad.get('message') or bad.text or '')[:600]
    want = {c['id'] for c in load_yaml(work / 'analysis/test-cases.yaml')['cases']}
    problems = [f"{k} {v}: {why.get(k, '')}" for k, v in sorted(cases.items()) if v != 'passed'] + [f'{k}: never executed' for k in sorted(want - set(cases))]
    if not cases: problems.append('no test report found: the suite did not run')
    if target == 'camel':
        lock = load_json(work / 'baseline/LOCK')
        if lock['files'] != hashes(work): problems.append('the frozen files have changed: the run is void')
    save_json(run / 'result.json', {'id': run.name, 'at': time.time(), 'target': target, 'cases': dict(sorted(cases.items())), 'failed': len(problems), 'why': why, 'tests': hashes(work)})
    gate(problems, f'{len(cases)} green cases on {target}')


main()
