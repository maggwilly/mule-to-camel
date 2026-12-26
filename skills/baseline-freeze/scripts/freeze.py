#!/usr/bin/env python3
"""Freeze the tests validated on Mule: freeze.py lock|verify <work/app>

lock requires every obligation to be covered or waived with a reason, then two green and identical runs against Mule. verify fails when a frozen file has changed.
"""
import hashlib, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import load_json, save_json, gate, fail

FROZEN = ['tests', 'contract', 'analysis/test-cases.yaml', 'analysis/obligations.json']
SKIP = {'target', '.citrus-jbang', '.git'}


def hashes(work):
    out = {}
    for top in FROZEN:
        p = work / top
        for f in ([p] if p.is_file() else sorted(p.rglob('*'))):
            # Line endings are normalised: a Windows and a Linux checkout give the same hash.
            if f.is_file() and not SKIP & set(f.relative_to(work).parts): out[f.relative_to(work).as_posix()] = hashlib.sha256(f.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
    return out


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ('lock', 'verify'): fail(__doc__)
    work = Path(sys.argv[2]); lock = work / 'baseline/LOCK'; now = hashes(work)
    if sys.argv[1] == 'verify':
        old = load_json(lock)['files']
        gate([f'modified: {f}' for f in old if f in now and now[f] != old[f]] + [f'deleted: {f}' for f in old if f not in now] + [f'added: {f}' for f in now if f not in old], f'{len(old)} files unchanged')
    if lock.exists(): fail('already frozen; to fix a test, delete baseline/LOCK with the person\'s approval and redo both runs')
    runs = sorted((load_json(p) for p in (work / 'runs').glob('*/result.json')), key=lambda r: r['at'])
    mule = [r for r in runs if r['target'] == 'mule' and r.get('tests') == now][-2:]
    problems = []
    # Green tests prove nothing about what they do not cover: coverage is checked here, not left to the previous stage.
    cov = subprocess.run([sys.executable, '-X', 'utf8', str(Path(__file__).resolve().parents[2] / 'test-case-design/scripts/obligations.py'), 'check', str(work)], capture_output=True, text=True, encoding='utf-8')
    if cov.returncode: problems += [f'coverage: {l[2:]}' for l in (cov.stdout + cov.stderr).splitlines() if l.startswith('- ')] or [f'coverage not checked: {cov.stderr[-300:]}']
    if len(mule) < 2: problems.append(f'{len(mule)} run(s) against Mule with these exact files, 2 expected')
    for r in mule:
        if r['failed'] or not r['cases']: problems.append(f"run {r['id']}: {r['failed']} failure(s), {len(r['cases'])} cases")
    if len(mule) == 2 and mule[0]['cases'] != mule[1]['cases']: problems.append('the two runs differ: a test is unstable')
    if problems: gate(problems, '')
    save_json(lock, {'at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'runs': [r['id'] for r in mule], 'cases': mule[1]['cases'], 'files': now})
    gate([], f"{len(now)} files frozen, {len(mule[1]['cases'])} baseline cases")


if __name__ == '__main__': main()
