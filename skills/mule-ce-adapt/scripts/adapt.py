#!/usr/bin/env python3
"""Adapt a copy of a Mule 4 application so that it starts on Mule CE.

adapt.py <source application> <work/app folder> [--env local] [--values test-values.properties] [--force]

Writes work/app/mule-ce/ and work/app/analysis/ce-adaptations.json. Applies the defects the person chose to fix,
written in work/app/analysis/decisions.yaml: [{id, kind: defect fixed, file, before, after, reason}].
Replaces custom connectors by standard elements: references/replacements.yaml, then work/app/analysis/replacements.yaml.
Codes: 0 adapted, 2 elements to handle by hand or Enterprise runtime required, 1 usage error.
"""
import argparse, re, shutil, sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
from m2c import NS, CORE, parse, mule_files, save_json, load_yaml, replacements, replacement, fail

EE, SECURE, GATEWAY = NS + 'ee/core', NS + 'secure-properties', NS + 'api-gateway'
DOC_NAME = 'doc:name'
MARK = '.m2c-ce'
# Modules with no equivalent in CE: never rewritten.
EE_ONLY = {'ee/batch': 'batch processing', 'batch': 'batch processing', 'ee/tracking': 'business tracking',
           'tracking': 'business tracking', 'ee/data-weave': 'Enterprise DataWeave module', 'ee/cache': 'cache'}
BUILD_PLUGIN = '4.1.2'   # builds with JDK 8 and 17
EE_PLUGINS = load_yaml(Path(__file__).resolve().parents[1] / 'references/enterprise-plugins.yaml')


class Adapter:
    def __init__(self, src, work, env, values):
        self.src, self.dst, self.env, self.values = src, work / 'mule-ce', env, values
        self.work, self.changes, self.blockers, self.warnings = work, [], [], []
        self.res = self.dst / 'src/main/resources'
        self.scripts = 0; self.secure = {}; self.rules = replacements(work)

    def change(self, rule, file, line, before, after):
        self.changes.append(dict(rule=rule, file=str(file), line=line, before=before, after=after))

    def block(self, file, line, what, why):
        self.blockers.append(dict(file=str(file), line=line, element=what, reason=why))

    # -- copie -------------------------------------------------------------
    def copy(self, force):
        if self.dst.exists() and any(self.dst.iterdir()):
            if not (force and (self.dst / MARK).exists()):
                fail(f'{self.dst} already exists; --force replaces a copy made by this script')
            remove(self.dst)
        shutil.copytree(self.src, self.dst, ignore=shutil.ignore_patterns('target', '.git', '.mule', '.idea', 'munit'))
        (self.dst / MARK).write_text(str(self.src), encoding='utf-8')

    # -- XML ---------------------------------------------------------------
    def flows(self):
        for path in mule_files(self.dst):
            data, edits = path.read_bytes(), []
            root, rel = parse(data), path.relative_to(self.dst).as_posix()
            self.data = data; self.visit(root, rel, edits)
            head_end = root.children[0].start if root.children else root.end
            for s, e, new in sorted(edits, key=lambda x: -x[0]):
                data = data[:s] + new.encode('utf-8') + data[e:]
            data = self.namespaces(data, root, head_end)
            text = data.decode('utf-8')
            new = text.replace('${secure::', '${ce-secure.').replace("p('secure::", "p('ce-secure.").replace('p("secure::', 'p("ce-secure.')
            if new != text: self.change('secure-ref', rel, 0, '${secure::key}', '${ce-secure.key}')
            path.write_bytes(new.encode('utf-8'))
            parse(path.read_bytes())  # must stay well-formed
        for dwl in self.res.rglob('*.dwl') if self.res.exists() else []:
            t = dwl.read_text(encoding='utf-8')
            n = re.sub(r"""p\((['"])secure::""", r'p(\1ce-secure.', t)
            if n != t: dwl.write_text(n, encoding='utf-8', newline='\n')

    def visit(self, node, rel, edits, only=None):
        for c in node.children if only is None else only:
            short = c.ns[len(NS):] if c.ns.startswith(NS) else c.ns
            rule = replacement(self.rules, c.ns)
            if rule: edits.append((c.start, c.end, self.replace(c, rule, rel)))
            elif c.ns == EE and c.local == 'transform':
                new = self.transform(c, rel)
                if new is not None: edits.append((c.start, c.end, new))
            elif c.ns == EE:
                self.block(rel, c.line, c.tag, 'Enterprise cache' if 'cache' in c.local else 'Enterprise element without a rule')
            elif short in EE_ONLY:
                self.block(rel, c.line, c.tag, EE_ONLY[short])
            elif c.ns == GATEWAY:
                edits.append((c.start, c.end, ''))
                self.change('api-gateway', rel, c.line, c.tag, 'removed; list its policies by hand')
            elif c.ns == SECURE and c.local == 'config':
                edits.append((c.start, c.end, self.secure_config(c, rel)))
            else:
                self.visit(c, rel, edits)

    def replace(self, c, rule, rel):
        """A custom connector's element, rewritten with standard elements."""
        to = (rule.get('elements') or {}).get(c.local)
        if to is None: self.block(rel, c.line, c.tag, f"no rule for this element in the replacement {rule['id']}"); return ''
        params = [x for x in c.children if x.ns == c.ns and x.local not in rule['elements']]; inner = [x for x in c.children if x not in params]; edits, body = [(x.start, x.end, '') for x in params if inner and inner[0].start < x.start < inner[-1].start], ''; self.visit(c, rel, edits, inner)
        if inner:
            body = self.data[inner[0].start:inner[-1].end]; base = inner[0].start
            for s, e, new in sorted(edits, key=lambda x: -x[0]): body = body[:s - base] + new.encode('utf-8') + body[e - base:]
            body = body.decode('utf-8')
        used = set()
        def fill(m):
            name, _, default = m[1].partition('|'); used.add(name)
            if name == '*': return body
            v = next((x.text.strip() for x in params if x.local == name[1:]), None) if name[0] == '>' else c.attr(name)
            return escape(default if v is None else v, {'"': '&quot;', '\n': '&#10;'})
        out = '' if to == 'remove' else body if to == 'unwrap' else re.sub(r'\{(\*|>?[\w:-]+(?:\|[^{}]*)?)\}', fill, to)
        if inner and to != 'unwrap' and '*' not in used: self.block(rel, c.line, c.tag, f"the replacement {rule['id']} loses the {len(inner)} processor(s) it contains: use {{*}} or unwrap")
        for p in set(re.findall(r'</?([\w-]+):', to)) - set(c.nsmap): self.block(rel, c.line, c.tag, f"the replacement {rule['id']} uses the prefix {p}, which this file does not declare")
        lost = sorted({k for k in c.attrs if not k.startswith('doc:') and k not in used | {'config-ref', 'configurationRef', 'name'}} | {'>' + x.local for x in params if '>' + x.local not in used}) if to != 'remove' else []
        self.change(f"replaced: {rule['id']}", rel, c.line, c.tag, (to if to in ('remove', 'unwrap') else out) + (f"; dropped: {', '.join(lost)}" if lost else ''))
        return out

    def transform(self, t, rel):
        outs = []
        for group in t.children:
            for o in group.children:
                kind = {'set-payload': 'payload', 'set-variable': 'var', 'set-attributes': 'attributes'}.get(o.local)
                if kind in (None, 'attributes'):
                    self.block(rel, o.line, o.tag, 'no CE equivalent to write the message attributes')
                    return None
                outs.append((kind, o.attr('variableName'), o))
        if not outs:
            self.change('ee:transform', rel, t.line, 'empty transformation', 'removed'); return ''
        exprs = [(k, v, self.script(o, rel)) for k, v, o in outs]
        if any(e is None for _, _, e in exprs): return None
        name = t.attr(DOC_NAME)
        doc = f' {DOC_NAME}={quoteattr(name)}' if name and t.nsmap.get('doc') else ''
        p = next((k + ':' for k, v in t.nsmap.items() if v == CORE and k), '')
        put = lambda k, v, e, d='': (f'<{p}set-payload value="{e}"{d}/>' if k == 'payload'
                                     else f'<{p}set-variable variableName={quoteattr(v)} value="{e}"{d}/>')
        if len(exprs) == 1:
            out = put(*exprs[0], doc)
        else:
            # Every output reads the original message: compute everything, then assign.
            tmp = [f'__ce_{t.line}_{i}' for i in range(len(exprs))]
            out = '\n'.join([put('var', n, e, doc if i == 0 else '') for i, (n, (_, _, e)) in enumerate(zip(tmp, exprs))]
                            + [put(k, v, f'#[vars.{n}]') for n, (k, v, _) in zip(tmp, exprs)]
                            + [f'<{p}remove-variable variableName="{n}"/>' for n in tmp])
        self.change('ee:transform', rel, t.line, f'{len(outs)} output(s)', out)
        return out

    def script(self, o, rel):
        ref = o.attr('resource')
        if ref:
            ref = re.sub(r'^classpath:(//)?', '', ref).lstrip('/')
            path = self.res / ref
            if not path.exists():
                self.block(rel, o.line, ref, 'DataWeave script not found'); return None
        else:
            self.scripts += 1
            ref = f'ce/{Path(rel).stem}-{o.line}-{self.scripts}.dwl'
            path = self.res / ref; path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(o.text.strip() + '\n', encoding='utf-8', newline='\n')
            self.change('inline-script', rel, o.line, 'script in the XML', 'src/main/resources/' + ref)
        if '${' in path.read_text(encoding='utf-8'):
            self.warnings.append(f'{ref} contains ${{…}}: Mule CE could resolve it as a property')
        return f'#[${{file::{ref}}}]'

    def namespaces(self, data, root, head_end):
        """Remove from the header the namespaces whose schemas do not exist in CE."""
        used = {c.ns for c in parse(data).walk()}
        head_len = len(data) - (len(data) - head_end) if head_end <= len(data) else len(data)
        head, rest = data[:head_len].decode('utf-8'), data[head_len:]
        for prefix, uri in list(root.nsmap.items()):
            if (uri in (EE, SECURE, GATEWAY) or replacement(self.rules, uri)) and uri not in used:
                head = re.sub(r'\s+xmlns:%s\s*=\s*("[^"]*"|\'[^\']*\')' % re.escape(prefix), '', head)
                head = re.sub(r'%s\s+\S+?\.xsd' % re.escape(uri), '', head)
        return head.encode('utf-8') + rest

    # -- encrypted properties ---------------------------------------------
    def secure_config(self, c, rel):
        ref = c.attr('file', '').replace('${env}', self.env).replace('${mule.env}', self.env)
        path = self.res / ref
        if '${' in ref or not path.exists():
            self.block(rel, c.line, c.attr('file'), f'encrypted file not found for environment {self.env}')
            return ''
        flat = flatten(load_yaml(path) or {}) if path.suffix in ('.yaml', '.yml') else properties(path)
        for k, v in flat.items():
            hidden = str(v).startswith('![')
            self.secure[k] = self.values.get(k, 'ce-test-' + k.replace('.', '-') if hidden else str(v))
        self.change('secure-properties', rel, c.line, c.attr('file'), 'config/ce-secure.properties, test values')
        first = len([x for x in self.changes if x['rule'] == 'secure-properties']) == 1
        return '<configuration-properties file="config/ce-secure.properties"/>' if first else ''

    def write_secure(self):
        if self.secure:
            f = self.res / 'config/ce-secure.properties'; f.parent.mkdir(parents=True, exist_ok=True)
            esc = lambda s: ''.join(ch if ord(ch) < 127 else f'\\u{ord(ch):04x}' for ch in s.replace('\\', '\\\\'))
            f.write_text(''.join(f'ce-secure.{k}={esc(v)}\n' for k, v in sorted(self.secure.items())), encoding='ascii')

    # -- build --------------------------------------------------------------
    def decided(self):
        """Defects of the source application that the person chose to fix: exact text, found once, after the adaptation."""
        f = self.work / 'analysis/decisions.yaml'
        for d in (load_yaml(f) or []) if f.exists() else []:
            if d.get('kind') != 'defect fixed': continue
            p = (self.dst / d['file']).resolve(); t = p.read_bytes().decode('utf-8') if p.is_relative_to(self.dst.resolve()) and p.is_file() else ''
            if not d.get('reason') or t.count(d['before']) != 1: self.block(d['file'], 0, d['id'], 'approved fix without a reason, or whose "before" text is not found exactly once'); continue
            line = t[:t.index(d['before'])].count('\n') + 1; p.write_bytes(t.replace(d['before'], d['after']).encode('utf-8'))
            if p.suffix == '.xml': parse(p.read_bytes())
            self.change('defect fixed', d['file'], line, d['before'], d['after'])

    def pom(self):
        pom = self.dst / 'pom.xml'
        if not pom.exists(): fail('pom.xml is missing')
        self.parents(pom, self.src / 'pom.xml', 1)
        poms = [pom, *sorted((self.dst / '.parents').glob('*/pom.xml'))]; props = {}
        for f in poms: [props.setdefault(x.local, x.text.strip()) for x in parse(f.read_bytes()).walk() if x.parent is not None and x.parent.local == 'properties']
        for f in poms:
            data = f.read_bytes(); edits, tags = [], []
            for n in parse(data).walk():
                val = lambda k: next((c.text.strip() for c in n.children if c.local == k), '')
                gav = val('groupId') + ':' + val('artifactId')
                if n.local == 'dependency':
                    if val('artifactId') == 'mule-secure-configuration-property-module' or val('groupId') == 'com.mulesoft.munit':
                        edits.append((n.start, n.end)); self.change('pom', f.relative_to(self.dst).as_posix(), n.line, gav, 'dependency removed')
                    elif r := next((r for r in self.rules if r.get('plugin') and re.fullmatch(r['plugin'], gav)), None):
                        edits.append((n.start, n.end)); self.change('pom', f.relative_to(self.dst).as_posix(), n.line, gav, f"dependency removed, replaced: {r['id']}")
                    elif val('classifier') == 'mule-plugin' and f == pom:
                        why = next((p['reason'] for p in EE_PLUGINS if re.fullmatch(p['match'], gav)), None)
                        if why: self.block('pom.xml', n.line, gav, why)
                elif n.local == 'plugin' and val('artifactId') == 'mule-maven-plugin' and (v := next((c for c in n.children if c.local == 'version'), None)) is not None:
                    now = re.sub(r'\$\{([^}]+)\}', lambda m: props.get(m[1], m[0]), v.text.strip())
                    # Plugins 3.x need classes that Maven 3.9 no longer has. It builds the JAR and is not part of it.
                    if re.match(r'\d', now) and version(now) < (4, 0): tags.append((v.start, v.end)); self.change('pom', f.relative_to(self.dst).as_posix(), v.line, f'mule-maven-plugin {now}', f'mule-maven-plugin {BUILD_PLUGIN}, build tool only')
                elif n.local == 'plugin' and val('artifactId') == 'munit-maven-plugin':
                    edits.append((n.start, n.end)); self.change('pom', f.relative_to(self.dst).as_posix(), n.line, gav, 'plugin removed')
            for s, e, new in sorted([(s, e, b'') for s, e in edits] + [(s, e, f'<version>{BUILD_PLUGIN}</version>'.encode()) for s, e in tags], reverse=True): data = data[:s] + new + data[e:]
            f.write_bytes(data)
        art = self.dst / 'mule-artifact.json'
        if art.exists():
            import json
            d = json.loads(art.read_text(encoding='utf-8')); before = dict(d)
            d['requiredProduct'] = 'MULE'; d.pop('secureProperties', None)
            # Mule 4.9+ refuses to build an application that does not declare Java 17.
            if version(d.get('minMuleVersion', '4.0')) >= (4, 9): d.setdefault('javaSpecificationVersions', ['17'])
            if d != before:
                save_json(art, d); 
                for k in sorted(set(d) | set(before)):
                    if d.get(k) != before.get(k): self.change('mule-artifact', 'mule-artifact.json', 0, f'{k} = {before.get(k)}', f'{k} = {d.get(k)}')

    def parents(self, copy, original, depth):
        """Copy local parent POMs into .parents/ so that the copy stays self-contained."""
        root = parse(copy.read_bytes())
        par = next((c for c in root.children if c.local == 'parent'), None)
        if par is None: return
        rel = next((c for c in par.children if c.local == 'relativePath'), None)
        up = (original.parent / (rel.text.strip() if rel is not None and rel.text.strip() else '../pom.xml')).resolve()
        if up.is_dir(): up /= 'pom.xml'
        if (rel is not None and not rel.text.strip()) or not up.exists(): return
        dest = self.dst / '.parents' / str(depth) / 'pom.xml'; dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(up, dest)
        new = f'<relativePath>{".parents/1/pom.xml" if depth == 1 else f"../{depth}/pom.xml"}</relativePath>'.encode()
        data = copy.read_bytes()
        if rel is not None: data = data[:rel.start] + new + data[rel.end:]
        else:
            i = data.rindex(b'</', par.start, par.end); data = data[:i] + new + data[i:]
        copy.write_bytes(data)
        self.parents(dest, up, depth + 1)


def remove(path):
    try: shutil.rmtree(path)
    except PermissionError: fail(f'{path} is used by another program: a build or a Mule is still running on this application')


def version(v):
    return tuple(int(x) for x in re.findall(r'\d+', v)[:2])


def flatten(d, prefix=''):
    out = {}
    for k, v in d.items():
        out.update(flatten(v, f'{prefix}{k}.') if isinstance(v, dict) else {f'{prefix}{k}': '' if v is None else v})
    return out


def properties(path):
    out = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if line.strip() and line.lstrip()[0] not in '#!':
            k, _, v = line.partition('='); out[k.strip()] = v.strip()
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source', type=Path); ap.add_argument('work', type=Path)
    ap.add_argument('--env', default='local'); ap.add_argument('--values', type=Path); ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    if not (a.source / 'src/main/mule').is_dir(): fail(f'{a.source} is not a Mule 4 application (no src/main/mule)')
    src, work = a.source.resolve(), a.work.resolve()
    if src == work / 'mule-ce' or work.is_relative_to(src): fail('the work folder must be outside the source')
    x = Adapter(src, work, a.env, properties(a.values) if a.values else {})
    x.copy(a.force); x.flows(); x.write_secure(); x.pom(); x.decided()
    save_json(work / 'analysis/ce-adaptations.json', dict(
        source=str(src), env=a.env, status='blocked' if x.blockers else 'adapted',
        changes=x.changes, warnings=x.warnings, blockers=x.blockers))
    print(f'{len(x.changes)} change(s), {len(x.warnings)} warning(s), {len(x.blockers)} blocker(s)')
    for w in x.warnings: print('  warning: ' + w)
    for b in x.blockers: print(f"  blocked: {b['file']}:{b['line']} {b['element']}: {b['reason']}")
    sys.exit(2 if x.blockers else 0)


if __name__ == '__main__':
    main()
