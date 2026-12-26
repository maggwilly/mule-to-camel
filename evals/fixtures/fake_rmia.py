"""Stands in for the rmia CLI in the self-check: keeps projects, one integration and one API in the folder FAKE_RMIA."""
import json, os, shutil, sys
from pathlib import Path
base = Path(os.environ['FAKE_RMIA']); a = sys.argv[1:]; opt = lambda o: a[a.index(o) + 1]
if (base / 'signed-out').exists() and a[0] == 'project': sys.exit('Error: the session has expired: run rmia login')
if a[:2] == ['config', 'show']: print(json.dumps({'businessUnit': {'id': '1', 'name': 'DEMO'}, 'businessUnits': [{'id': '1', 'name': 'DEMO'}]})); sys.exit()
J, I, A = (lambda x: (print(json.dumps(x)), sys.exit())), base / 'it.json', base / 'api.json'; rd = lambda f: json.loads(f.read_text()) if f.exists() else None; on = lambda x: (base / x).exists(); wr = lambda f, **k: f.write_text(json.dumps({**(rd(f) or {}), **k}))
if a[:2] == ['env', 'list']: J([{'name': 'n1', 'alias': 'dev', 'type': 'development'}, {'name': 'n2', 'alias': 'prod', 'type': 'production'}])
if a[:2] == ['project', 'history']: J({'commits': [{'commit': 'new'}]})
if a[:2] == ['build', 'logs']: print('[ERROR] release version 21 not supported'); sys.exit()
if a[0] == 'integration':
    c, x = a[1], rd(I)
    if c == 'list': J({'applications': [{'components': [{'name': x['name']}]}] if x else []})
    if c == 'create': wr(I, name=a[2], project=opt('--project'), vars=[], up=None)
    if c == 'capacity' and a[2] == 'list': J({'settings': {'vars': x['vars']} if x['vars'] else {}})
    if c == 'capacity': wr(I, vars=json.loads(Path(opt('--file')).read_text())['vars'])
    if c == 'recycle': wr(I, up=None)
    if c == 'apply' and x['up'] != 'red': wr(I, up='red' if on('broken') else 'green')   # the engine keeps a failed build
    if c == 'status': J({'application': 'app', 'state': {'label': 'Running' if x['up'] == 'green' else 'Failed', 'signal': x['up'] or 'gray', 'detail': 'd'}, 'instances': [{'ready': '1/1'}] if x['up'] == 'green' else [], 'endpoints': [], 'details': {'source': {'url': f"https://vcs/1/{x['project']}.git", 'refKind': 'branch', 'commit': 'old-one' if on('stale') else 'new'}}})
    if c == 'health': J({'state': 'Running', 'signal': x['up'], 'probes': {'result': 'passing'}, 'instances': [{'restarts': 0}]})
    if c == 'errors': J({'groups': [{'count': 2, 'logger': 'l', 'message': 'boom'}] if on('errors') else []})
    if c == 'routes': J({'routes': [{'id': 'r', 'exchanges': 0}]})
    sys.exit()
if a[:2] == ['api', 'gateway']: J({'component': 'gw', 'alias': 'edge', 'details': {'exposure': 'public'}} if a[2] == 'status' else {'listeners': [{'settings': {'name': 'https', 'protocol': 'HTTPS', 'port': 443, 'hostname': 'gw.test'}, 'gateway': {'listenerPort': 443, 'parentRefs': [{'name': 'gw', 'sectionName': 'https'}]}}]})
if a[:2] == ['api', 'instance']:
    c, x = a[2], rd(A)
    if c == 'list': J({'applications': [{'components': [{'name': x['name']}]}] if x else []})
    if c == 'create': s = json.loads(Path(opt('--file')).read_text()); wr(A, name=a[3], up=False, backend=s['backend'], gateway=s['gateway'])
    if c in ('apply', 'recycle'): wr(A, up=c == 'apply')
    if c == 'status': J({'state': {'signal': 'green' if x['up'] else 'gray'}, 'details': {'url': os.environ['FAKE_URL']}})
    sys.exit()
if a[0] == 'schema':
    c, x, f = a[1], rd(base / 'schema.json'), base / 'schema.json'
    if c == 'show': J({'version': {'version': x['v']}, 'content': x['c']}) if x and x['n'] == a[2] else sys.exit(f'Error: no schema {a[2]} in the business unit')
    if c == 'check': J({'valid': not on('bad-schema'), 'problems': [{'message': 'no paths'}] if on('bad-schema') else []})
    if c == 'publish': wr(f, n=a[2], v=opt('--version') if '--version' in a else '9.9.9', c=Path(opt('--file')).read_text(encoding='utf-8')); sys.exit()
if a[:2] == ['project', 'wiki']:
    f = base / 'wiki.md'; c = a[2]
    if '--help' in a: print('' if on('old-cli') else '--if-revision'); sys.exit()
    if c == 'list': J({'pages': [{'title': 'Migration'}] if f.exists() else []})
    if c == 'read': J({'title': 'Migration', 'revision': 'r1', 'content': f.read_text(encoding='utf-8')})
    if c == 'write': shutil.copyfile(opt('--file'), f); sys.exit()
cmd, p = a[1], base / 'projects'; p.mkdir(exist_ok=True)
if cmd == 'list': print(json.dumps({'items': [{'name': d.name} for d in p.iterdir()]}))
elif cmd == 'create': (p / a[2]).mkdir(); (p / a[2] / 'README.md').write_text('first commit')
elif cmd == 'fetch': shutil.copytree(p / a[2], opt('--dir'))
elif cmd == 'push': shutil.rmtree(p / opt('--project')); shutil.copytree(a[2], p / opt('--project')); print('1 commit')
elif cmd == 'validate': print(json.dumps({'valid': not (base / 'invalid').exists()}))
