#!/usr/bin/env python3
"""List the log format and every logger: log_map.py <source application> <work/app>

Writes analysis/logs.json. The gate closes when a logger writes sensitive data in clear without a decision.
"""
import re, sys
from pathlib import Path
import xml.etree.ElementTree as ET
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import load_json, load_yaml, save_json, replacements, gate, fail

SENSIBLE = re.compile(r'password|passwd|secret|token|api_?key|authorization|\bpan\b|card_?number|cvv|iban|\bssn\b|\bcpf\b', re.I)
QUARKUS = {'JsonTemplateLayout': 'quarkus-logging-json', 'JsonLayout': 'quarkus-logging-json', 'JSONLayout': 'quarkus-logging-json', 'PatternLayout': 'quarkus.log.console.format'}


def main():
    if len(sys.argv) != 3: fail(__doc__)
    app, work = Path(sys.argv[1]), Path(sys.argv[2]); inv = load_json(work / 'analysis/inventory.json')
    dec = work / 'analysis/logs.decisions.yaml'; dec = load_yaml(dec) or {} if dec.exists() else {}
    f = app / 'src/main/resources/log4j2.xml'; appenders, levels = [], []
    if f.exists():
        root = ET.parse(f).getroot(); t = lambda e: e.tag.rpartition('}')[2]
        for a in root.iter():
            if t(a) == 'Appenders':
                for x in a:
                    lay = next((c for c in x.iter() if t(c).endswith('Layout')), None)
                    appenders.append({'type': t(x), 'name': x.get('name'), 'target': x.get('fileName') or x.get('url') or x.get('target'), 'layout': t(lay) if lay is not None else None,
                        'layoutAttrs': dict(lay.attrib) if lay is not None else {}, 'fields': [dict(c.attrib) for c in lay.iter() if c is not lay] if lay is not None else [], 'quarkus': QUARKUS.get(t(lay)) if lay is not None else None})
            if t(a) in ('Logger', 'AsyncLogger', 'Root', 'AsyncRoot'): levels.append({'name': a.get('name', 'root'), 'level': a.get('level')})
        for a in appenders:
            uri = a['layoutAttrs'].get('eventTemplateUri', '')
            if uri.startswith('classpath:'):
                p = app / 'src/main/resources' / uri[10:]
                if p.exists(): a['template'] = load_json(p)
    logs, problems = [], []; free = [r for r in replacements(work) if r.get('logs') == 'free' and r.get('plugin')]; gone = sorted({r['id'] for r in free for d in inv['dependencies'] if re.fullmatch(r['plugin'], f"{d.get('groupId')}:{d.get('artifactId')}")})
    for e in inv['elements']:
        if e['kind'] != 'core:logger' and 'json-logger' not in e['kind']: continue
        m = e['attrs'].get('message', '') or ('' if gone else ' '.join(p['text'] for p in e['params']))
        fields = re.findall(r'[{,]\s*"?([A-Za-z_]\w*)"?\s*:', m) if '{' in m else []
        ev = re.search(r'event"?\s*:\s*"([^"]+)"', m)
        s = sorted({x.lower() for x in SENSIBLE.findall(m)}); whole = bool(re.search(r'#\[\s*(payload|attributes|message)\s*\]', m))
        logs.append({'id': e['id'], 'at': f"{e['file']}:{e['line']}", 'level': e['attrs'].get('level') or e['attrs'].get('priority') or 'INFO', 'category': e['attrs'].get('category'), 'event': ev[1] if ev else None, 'fields': fields, 'message': m, 'sensitive': s, 'wholeMessage': whole})
        if (s or whole) and e['id'] not in dec: problems.append(f"{e['file']}:{e['line']} {'writes the whole message' if whole else 'mentions ' + ', '.join(s)}: decide in logs.decisions.yaml (keep, mask, remove)")
    save_json(work / 'analysis/logs.json', {'format': 'free' if gone else 'same', 'replaced': gone, 'appenders': appenders, 'levels': levels, 'loggers': logs, 'correlation': 'correlationId' in str(appenders) + str(logs)})
    print(f"{len(logs)} loggers, {len(appenders)} destinations, format: {', '.join(sorted({a['layout'] or 'none' for a in appenders})) or 'Mule default (no log4j2.xml)'}")
    if gone: print(f"{', '.join(gone)} replaced by the standard logger: keep the message, the level, the correlation id and the masking; the layout is free")
    gate(problems, 'format recorded, no sensitive data without a decision')


main()
