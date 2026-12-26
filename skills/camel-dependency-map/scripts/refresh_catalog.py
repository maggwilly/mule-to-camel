#!/usr/bin/env python3
"""Download the official Camel Quarkus catalogue and check catalog/mule-to-camel.yaml.

refresh_catalog.py [--version 3.40.1]   Without network access, re-reads the saved catalogue.
"""
import argparse, io, json, re, sys, urllib.request, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import PLUGIN, load_yaml, load_json, save_json, gate

OUT = PLUGIN / 'catalog/camel-quarkus.json'
KEEP = {'components': 'component', 'dataformats': 'dataformat', 'languages': 'language', 'others': 'other'}


def fetch(v):
    url = f'https://repo1.maven.org/maven2/org/apache/camel/quarkus/camel-quarkus-catalog/{v}/camel-quarkus-catalog-{v}.jar'
    z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(url, timeout=60).read()))
    cat = {'version': v, 'source': url, 'entries': {}}
    for n in z.namelist():
        m = re.search(r'catalog/quarkus/(\w+)/([^/]+)\.json$', n)
        if not m or m[1] not in KEEP: continue
        e = json.loads(z.read(n)).get(KEEP[m[1]])
        if not e: continue
        cat.setdefault('camel', e.get('metadata', {}).get('camelVersion')); cat.setdefault('quarkus', e.get('metadata', {}).get('quarkusVersion'))
        name = e.get('scheme') or e['name']
        cat['entries'][name if name not in cat['entries'] else f'{m[1]}:{name}'] = {
            'kind': m[1][:-1], 'artifact': e.get('artifactId'), 'title': e.get('title'), 'native': bool(e.get('nativeSupported')), 'deprecated': bool(e.get('deprecated'))}
    save_json(OUT, cat); return cat


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument('--version'); a = ap.parse_args()
    cat = fetch(a.version) if a.version else load_json(OUT)
    m = load_yaml(PLUGIN / 'catalog/mule-to-camel.yaml'); bad = []
    for r in [*m['connectors'], *({'match': k, **v} for k, v in m['core'].items())]:
        for c in r.get('camel', []):
            e = cat['entries'].get(c)
            if not e: bad.append(f"{r['match']}: {c} is not in catalogue {cat['version']}")
            elif e['deprecated']: bad.append(f"{r['match']}: {c} is deprecated")
    print(f"Camel Quarkus {cat['version']}, Camel {cat.get('camel')}, Quarkus {cat.get('quarkus')}: {len(cat['entries'])} entries")
    gate(bad, 'every target exists')


main()
