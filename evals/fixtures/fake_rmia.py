"""Stands in for the rmia CLI in the self-check: keeps projects in the folder FAKE_RMIA."""
import json, os, shutil, sys
from pathlib import Path
base = Path(os.environ['FAKE_RMIA']); a = sys.argv[1:]; opt = lambda o: a[a.index(o) + 1]
if (base / 'signed-out').exists() and a[0] == 'project': sys.exit('Error: the session has expired: run rmia login')
if a[:2] == ['config', 'show']: print(json.dumps({'businessUnit': {'id': '1', 'name': 'DEMO'}, 'businessUnits': [{'id': '1', 'name': 'DEMO'}]})); sys.exit()
cmd, p = a[1], base / 'projects'; p.mkdir(exist_ok=True)
if cmd == 'list': print(json.dumps({'items': [{'name': d.name} for d in p.iterdir()]}))
elif cmd == 'create': (p / a[2]).mkdir(); (p / a[2] / 'README.md').write_text('first commit')
elif cmd == 'fetch': shutil.copytree(p / a[2], opt('--dir'))
elif cmd == 'push': shutil.rmtree(p / opt('--project')); shutil.copytree(a[2], p / opt('--project')); print('1 commit')
elif cmd == 'validate': print(json.dumps({'valid': not (base / 'invalid').exists()}))
