#!/usr/bin/env python3
"""State of a migration: stage order and status, resume after an interruption.

state.py init <work/app> <source application>    state.py show <work/app>
state.py done <work/app> <stage>                 state.py approve <work/app> <stage> --by <name>
state.py overview <work>                         every application of the folder
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import load_json, save_json, fail

# stage: (skills, evidence expected on disk, human approval required)
STEPS = {
    'preflight': (['preflight'], ['analysis/preflight.json'], False),
    'inventory': (['mule-inventory'], ['analysis/inventory.json'], False),
    'adapt': (['mule-ce-adapt'], ['analysis/ce-adaptations.json', 'dist/mule/app.jar'], False),
    'map': (['mule-flow-map', 'mule-error-map', 'mule-log-map', 'camel-dependency-map'], ['analysis/flow-map.md', 'analysis/errors.json', 'analysis/logs.json', 'analysis/dependencies.json'], True),
    'cases': (['test-case-design'], ['analysis/obligations.json', 'analysis/test-cases.yaml'], True),
    'tests': (['citrus-author'], ['tests/servers.yaml'], False),
    'mule-green': (['bench-env', 'parity-run'], ['runs'], False),
    'freeze': (['baseline-freeze'], ['baseline/LOCK'], True),
    'contract': (['raml-to-openapi'], ['contract/openapi.yaml'], False),
    'translate': (['dataweave-to-jsonata'], ['analysis/transformations.json', 'analysis/verified-on-mule.json'], False),
    'camel': (['camel-project', 'camel-examples'], ['camel/pom.xml', 'dist/camel/quarkus-run.jar'], False),
    'parity': (['parity-run', 'parity-diagnose'], ['REPORT.md'], True),
}


def show(s):
    for k, (skills, _, human) in STEPS.items():
        x = s['steps'].get(k, {}); mark = 'done' if x.get('done') else 'to do'
        if x.get('done') and human: mark += f", approved by {x['by']}" if x.get('by') else ', APPROVAL PENDING'
        print(f"{k:12} {mark:32} {', '.join(skills)}")


def main():
    a = sys.argv[1:]
    if len(a) < 2: fail(__doc__)
    work = Path(a[1]); f = work / 'state.json'
    if a[0] == 'overview':
        for p in sorted(work.glob('*/state.json')):
            s = load_json(p); nxt = next((k for k in STEPS if not s['steps'].get(k, {}).get('done')), 'finished'); print(f"{s['app']:32} {sum(bool(x.get('done')) for x in s['steps'].values()):2}/{len(STEPS)}  next: {nxt}")
        return
    if a[0] == 'init':
        if f.exists(): fail('already started: state.py show')
        save_json(f, {'app': work.name, 'source': str(Path(a[2]).resolve()), 'steps': {}}); return show(load_json(f))
    s = load_json(f)
    if a[0] == 'show': return show(s)
    if len(a) < 3 or a[2] not in STEPS: fail('unknown stage: ' + ', '.join(STEPS))
    step = a[2]; before = list(STEPS)[:list(STEPS).index(step)]
    if a[0] == 'done':
        for b in before:
            if not s['steps'].get(b, {}).get('done'): fail(f'{b} is not finished')
            if STEPS[b][2] and not s['steps'][b].get('by'): fail(f'{b} is waiting for a person\'s approval')
        miss = [p for p in STEPS[step][1] if not (work / p).exists()]
        if miss: fail(f'missing evidence: {", ".join(miss)}')
        s['steps'][step] = {'done': time.strftime('%Y-%m-%dT%H:%M:%S')}
        for later in list(STEPS)[list(STEPS).index(step) + 1:]: s['steps'].pop(later, None)  # redoing a stage invalidates the following ones
    elif a[0] == 'approve':
        if '--by' not in a or not s['steps'].get(step, {}).get('done'): fail('a finished stage and --by are required')
        s['steps'][step]['by'] = a[a.index('--by') + 1]
    else: fail(__doc__)
    save_json(f, s); show(s)


main()
