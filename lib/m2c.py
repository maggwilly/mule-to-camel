"""Helpers shared by the scripts of the m2c skills."""
import json, re, sys
from pathlib import Path
from xml.parsers import expat

PLUGIN = Path(__file__).resolve().parents[1]
NS = 'http://www.mulesoft.org/schema/mule/'
CORE, DOC = NS + 'core', NS + 'documentation'

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8'); sys.stderr.reconfigure(encoding='utf-8')


class Node:
    """XML element with its exact position (in bytes) in the file."""
    __slots__ = 'tag prefix local ns attrs children text start end line parent nsmap'.split()

    def attr(self, name, default=None):
        return self.attrs.get(name, default)

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()

    @property
    def kind(self):
        """Short, stable name: 'core:logger', 'http:request', 'ee/core:transform'."""
        return f"{self.ns[len(NS):] if self.ns.startswith(NS) else self.ns}:{self.local}"


def parse(data: bytes) -> Node:
    p = expat.ParserCreate()
    stack, root = [], []

    def tag_end(i):
        quote = None
        while True:
            ch = data[i:i + 1]
            if quote:
                if ch == quote: quote = None
            elif ch in (b'"', b"'"): quote = ch
            elif ch == b'>': return i + 1
            i += 1

    def start(tag, attrs):
        n = Node()
        n.parent = stack[-1] if stack else None
        n.nsmap = dict(n.parent.nsmap) if n.parent else {}
        for k, v in attrs.items():
            if k == 'xmlns': n.nsmap[''] = v
            elif k.startswith('xmlns:'): n.nsmap[k[6:]] = v
        n.tag, n.attrs, n.children, n.text = tag, attrs, [], ''
        n.prefix, _, n.local = tag.rpartition(':')
        n.ns = n.nsmap.get(n.prefix, '')
        n.start, n.line = p.CurrentByteIndex, p.CurrentLineNumber
        if stack: stack[-1].children.append(n)
        else: root.append(n)
        stack.append(n)

    def end(_):
        n = stack.pop()
        e = tag_end(n.start)
        n.end = e if data[e - 2:e - 1] == b'/' else data.index(b'>', p.CurrentByteIndex) + 1

    def chars(s):
        stack[-1].text += s

    p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = start, end, chars
    p.Parse(data, True)
    return root[0]


def mule_files(app: Path):
    return sorted((app / 'src/main/mule').rglob('*.xml'))


def load_json(path, default=None):
    path = Path(path)
    if not path.exists():
        if default is not None: return default
        fail(f'File not found: {path}')
    return json.loads(path.read_text(encoding='utf-8'))


def save_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def load_yaml(path):
    try:
        import yaml
    except ImportError:
        fail('PyYAML is missing: pip install -r requirements.txt')
    path = Path(path)
    if not path.exists(): fail(f'File not found: {path}')
    return yaml.safe_load(path.read_text(encoding='utf-8'))


FRENCH = set('le la les des une du et est sont dans avec pour sur qui que ne pas par ou au aux ce cette sans plus chaque mais donc'.split())


def french(text):
    """True when a document is written in French. Code, quotes and quoted messages are left out: application texts keep their language."""
    text = re.sub(r'```.*?```|`[^`\n]*`|"[^"\n]*"|“[^”\n]*”|<!--.*?-->', ' ', text, flags=re.S)
    for part in re.split(r'\n\s*\n', text):   # by paragraph, so that one French section in an English document is seen
        w = re.findall(r"[^\W\d_]+", part.lower()); n = [x for x in w if x in FRENCH]
        if len(n) >= 3 and len(set(n)) >= 2 and len(n) > .08 * len(w): return True
    return False


def trace_rows(text):
    """The Mule flows of a TRACE.md: {flow: Camel route or reason}."""
    rows = {}
    for l in text.splitlines():
        m = re.match(r'\|\s*`([^`]+)`\s*\|(.*)\|\s*$', l)
        if m: rows[m[1].replace('\\|', '|')] = m[2].split(' | ')[0].strip()
    return rows


def replacements(work=None):
    """Custom connectors replaced by standard elements: the project's rules, then the toolbox's."""
    own = Path(work) / 'analysis/replacements.yaml' if work else None; own = (load_yaml(own) or []) if own and own.exists() else []
    for r in own:
        if len(str(r.get('reason') or '')) < 10 or not r.get('approvedBy'): fail(f"replacements.yaml, {r.get('id')}: reason and approvedBy are required, replacing a connector changes what the tests run on")
    return own + load_yaml(PLUGIN / 'skills/mule-ce-adapt/references/replacements.yaml')


def replacement(rules, uri): return next((r for r in rules if re.fullmatch(r['namespace'], uri)), None)


def fail(message, code=1):
    print('ERROR ' + message, file=sys.stderr); sys.exit(code)


def gate(problems, ok):
    """Stage gate: exit code 0 when there is no problem, otherwise 2 and the list."""
    if problems:
        for x in problems: print('- ' + x, file=sys.stderr)
        print(f'GATE CLOSED: {len(problems)} problem(s)', file=sys.stderr); sys.exit(2)
    print('GATE OPEN: ' + ok); sys.exit(0)


def slug(s):
    return re.sub(r'[^A-Za-z0-9]+', '-', s).strip('-').lower()
