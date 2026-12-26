#!/usr/bin/env python3
"""Try one side of a transformation in about a second, without Mule nor a Camel project.

try.py dw <script.dwl | expression> [name=file ...] [--root <folder of the modules>]
    try.py dw src/main/resources/dw/order.dwl payload=in.json vars=vars.json --root src/main/resources
    try.py dw "payload.order.*line map $.@id" payload=order.xml
try.py camel <step> [<step> ...] --in <file> [--root <src/main/resources of the Camel project>]
    try.py camel "xj:identity?transformDirection=XML2JSON" "jsonata:mapping/x.jsonata?inputType=JsonString&outputType=JsonString" --in order.xml --root camel/src/main/resources
    a step is any Camel endpoint: jsonata, xj, xslt-saxon, validator, json-validator, language:xpath:…, dataformat:csv:unmarshal?useMaps=true
The format of a file comes from its extension: .json .xml .csv .txt .yaml
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
import transform
from m2c import fail

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('side', choices=['dw', 'camel']); ap.add_argument('what', nargs='+'); ap.add_argument('--root', type=Path, default=Path('.')); ap.add_argument('--in', dest='file', type=Path)
a = ap.parse_args()
if a.side == 'dw':
    mime = {v: k for k, v in reversed(transform.EXT.items())}; s = Path(a.what[0]); ins = {}
    for x in a.what[1:]:
        k, _, f = x.partition('='); f = Path(f); ins[k] = (f.read_text(encoding='utf-8'), mime.get(f.suffix, 'application/json'))
    r = transform.dataweave(s.read_text(encoding='utf-8') if s.suffix == '.dwl' else a.what[0], ins, a.root)
else:
    if not a.file: fail('--in is required')
    r = transform.camel([{'id': 0, 'steps': a.what, 'input': a.file.read_text(encoding='utf-8')}], a.root)[0]
if 'error' in r: fail(f"{r.get('step', 'DataWeave')}: {r['error']}", 2)
print(r['value'])
