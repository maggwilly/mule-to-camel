#!/usr/bin/env python3
"""Convert a RAML 1.0 (or 0.8) contract to OpenAPI 3.0.3, or normalise an existing OpenAPI contract.

convert.py <contract.raml|openapi.yaml|json> <work/app>/contract/openapi.yaml

Resolves !include, uses, types, traits, resourceTypes, overlays and extensions. Gives each operation a stable
operationId, which the routes need. The gate closes when a construct has no equivalent
and is not listed in contract/decisions.yaml (a list of texts).
"""
import copy, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'lib'))
import yaml
from m2c import load_yaml, gate, fail

METHODS = 'get post put patch delete head options trace connect'.split()
FACETS = {'minLength', 'maxLength', 'pattern', 'minimum', 'maximum', 'multipleOf', 'minItems', 'maxItems', 'uniqueItems', 'minProperties', 'maxProperties', 'enum', 'default', 'description'}
SCALAR = {'string': {'type': 'string'}, 'number': {'type': 'number'}, 'integer': {'type': 'integer'}, 'boolean': {'type': 'boolean'}, 'any': {}, 'nil': {'nullable': True, 'enum': [None]}, 'object': {'type': 'object'}, 'array': {'type': 'array', 'items': {}},
          'date-only': {'type': 'string', 'format': 'date'}, 'datetime': {'type': 'string', 'format': 'date-time'}, 'date': {'type': 'string', 'format': 'date-time'},
          'time-only': {'type': 'string', 'pattern': r'^\d{2}:\d{2}:\d{2}(\.\d+)?$'}, 'datetime-only': {'type': 'string', 'pattern': r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?$'}, 'file': {'type': 'string', 'format': 'binary'}}
NUM = {'int8': 'int32', 'int16': 'int32', 'int32': 'int32', 'int': 'int32', 'int64': 'int64', 'long': 'int64', 'float': 'float', 'double': 'double'}
lost, notes = [], []


class Raw(str): pass


def load(path):
    path = Path(path).resolve()
    if not path.exists(): fail(f'missing include: {path}')
    text = path.read_text(encoding='utf-8-sig')
    class L(yaml.SafeLoader): pass
    # YAML 1.2, like RAML: yes, no, on and off stay text; so does a date.
    L.yaml_implicit_resolvers = {k: [(t, r) for t, r in v if t not in ('tag:yaml.org,2002:bool', 'tag:yaml.org,2002:timestamp')] for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()}
    L.add_implicit_resolver('tag:yaml.org,2002:bool', re.compile(r'^(?:true|True|TRUE|false|False|FALSE)$'), list('tTfF'))
    def include(loader, node):
        f = path.parent / loader.construct_scalar(node).split('#')[0]
        if f.suffix.lower() in ('.raml', '.yaml', '.yml'): return load(f)
        if not f.exists(): fail(f'missing include: {f}')
        return Raw(f.read_text(encoding='utf-8-sig'))
    L.add_constructor('!include', include)
    try: d = yaml.load(text, L)
    except yaml.YAMLError:   # {name?: string} and {type: x[]} or x? inside braces: allowed in RAML, rejected by PyYAML
        text = re.sub(r'([{,]\s*)([\w.-]+\?)(\s*:)', r'\1"\2"\3', text)
        text = re.sub(r'(:\s*)((?:<<[^>]+>>|[A-Za-z_][\w.-]*)(?:\?|(?:\[\])+\??))(?=\s*[,}])', r'\1"\2"', text)
        try: d = yaml.load(text, L)
        except yaml.YAMLError as e: fail(f'{path.name} is unreadable: {e}')
    if isinstance(d, dict) and isinstance(d.get('uses'), dict):
        d['uses'] = {k: load(path.parent / v) for k, v in d['uses'].items()}
    return d


def aslist(v): return [] if v is None else v if isinstance(v, list) else [v]


class Converter:
    def __init__(self, raml, version):
        self.r, self.v, self.types, self.done, self.ids = raml, version, {}, {}, set()
        self.collect(raml, '')

    def named(self, lib, key):
        v = lib.get(key) or {}
        return {k: x for d in v for k, x in d.items()} if isinstance(v, list) else v

    def collect(self, lib, prefix):
        for key in ('types', 'schemas'):
            for k, v in self.named(lib, key).items(): self.types[prefix + k] = (v, prefix)
        for k, l in (lib.get('uses') or {}).items(): self.collect(l or {}, prefix + k + '.')

    def lookup(self, key, name, lib=None):
        lib = lib or self.r
        if '.' in name:
            a, b = name.split('.', 1); return self.lookup(key, b, (lib.get('uses') or {}).get(a) or fail(f'library {a} is missing'))
        t = self.named(lib, key).get(name)
        if t is None: fail(f'{key} {name} not found')
        return t

    # --- types ---
    def ref(self, name):
        key = re.sub(r'[^A-Za-z0-9._-]', '_', name)
        if key not in self.done:
            self.done[key] = {}; d, prefix = self.types[name]; self.done[key] = self.schema(d, prefix)
        return {'$ref': f'#/components/schemas/{key}'}

    def expr(self, s, prefix):
        s = s.strip()
        depth, parts, cur = 0, [], ''
        for ch in s:
            depth += (ch == '(') - (ch == ')')
            if ch == '|' and depth == 0: parts.append(cur); cur = ''
            else: cur += ch
        parts.append(cur)
        if len(parts) > 1:
            nil = any(p.strip() == 'nil' for p in parts); alts = [self.expr(p, prefix) for p in parts if p.strip() != 'nil']
            return self.nullable(alts[0]) if nil and len(alts) == 1 else {'anyOf': alts, **({'nullable': True} if nil else {})}
        if s.endswith('[]'): return {'type': 'array', 'items': self.expr(s[:-2], prefix)}
        if s.endswith('?'): return self.nullable(self.expr(s[:-1], prefix))
        if s.startswith('(') and s.endswith(')'): return self.expr(s[1:-1], prefix)
        if prefix + s in self.types: return self.ref(prefix + s)
        if s in self.types: return self.ref(s)
        if s in SCALAR: return copy.deepcopy(SCALAR[s])
        if s[:1] in '{<': return self.external(s)
        fail(f'unknown type: {s}')

    def nullable(self, s): return {'allOf': [s], 'nullable': True} if '$ref' in s else {**s, 'nullable': True}

    def external(self, s):
        if s.lstrip().startswith('<'): lost.append('XSD schema: keep the file and validate in the route with the validator component'); return {'type': 'object', 'x-xsd': True}
        try: d = json.loads(s)
        except ValueError as e: fail(f'unreadable JSON schema: {e}')
        def fix(n):
            if isinstance(n, list): return [fix(x) for x in n]
            if not isinstance(n, dict): return n
            n = {k: v for k, v in n.items() if k not in ('$schema', 'id', '$id')}
            for bad in ('patternProperties', 'dependencies', 'if', 'then', 'else', 'contains', 'propertyNames'):
                if bad in n and not isinstance(n.get('properties', {}).get(bad), dict): lost.append(f'JSON schema: {bad} does not exist in OpenAPI 3.0'); n.pop(bad)
            if isinstance(n.get('type'), list):
                t = [x for x in n['type'] if x != 'null']; nul = len(t) < len(n.pop('type')); n.update({'type': t[0]} if len(t) == 1 else {'anyOf': [{'type': x} for x in t]}); n.update({'nullable': True} if nul else {})
            if 'const' in n: n['enum'] = [n.pop('const')]
            for lo, ex in (('minimum', 'exclusiveMinimum'), ('maximum', 'exclusiveMaximum')):
                if isinstance(n.get(ex), (int, float)) and not isinstance(n[ex], bool): n[lo] = n[ex]; n[ex] = True
            if isinstance(n.get('$ref'), str) and n['$ref'].startswith(('#/definitions/', '#/$defs/')):
                k = n['$ref'].split('/')[-1]; self.done.setdefault(k, {}); defs = d.get('definitions') or d.get('$defs') or {}
                if not self.done[k]: self.done[k] = {'type': 'object'}; self.done[k] = fix(defs.get(k, {}))
                return {'$ref': f'#/components/schemas/{k}'}
            return {k: fix(v) for k, v in n.items() if k not in ('definitions', '$defs')}
        return fix(d)

    def schema(self, d, prefix=''):
        if d is None: return {'type': 'string'}
        if isinstance(d, str): return self.expr(d, prefix)
        if isinstance(d, list): return {'allOf': [self.expr(x, prefix) for x in d]}
        d = dict(d); t = d.pop('type', d.pop('schema', None)); out = {}
        if isinstance(t, dict): out = self.schema(t, prefix)
        elif isinstance(t, list): out = {'allOf': [self.expr(x, prefix) for x in t]} if len(t) > 1 else self.expr(t[0], prefix)
        elif t: out = self.expr(t, prefix)
        elif 'properties' in d or 'additionalProperties' in d: out = {'type': 'object'}
        elif 'items' in d: out = {'type': 'array', 'items': {}}
        else: out = {'type': 'string'}
        own = {}
        for k, v in d.items():
            if k in FACETS: own[k] = v
            elif k == 'displayName': own['title'] = v
            elif k == 'items': own['items'] = self.schema(v, prefix)
            elif k == 'format': own['format'] = NUM.get(v, v)
            elif k in ('example', 'examples'): own['example'] = self.example(v, k)
            elif k == 'discriminator': own['discriminator'] = {'propertyName': v}
            elif k == 'discriminatorValue': own['x-discriminator-value'] = v
            elif k == 'fileTypes': own['x-file-types'] = v; notes.append('fileTypes: file types to check in the route')
            elif k == 'additionalProperties':
                if v is False: own[k] = False
            elif k == 'properties':
                props, req = {}, []
                for n, p in (v or {}).items():
                    if re.fullmatch(r'/.*/', n):
                        own['additionalProperties'] = self.schema(p, prefix)
                        if n not in ('//', '/.*/', '/^.*$/'): lost.append(f'pattern property {n}: any key is accepted in OpenAPI 3.0')
                        continue
                    opt = n.endswith('?'); q = p
                    if isinstance(p, dict) and 'required' in p: opt = not p['required']; q = {k: x for k, x in p.items() if k != 'required'}; key = n
                    else: key = n[:-1] if opt else n
                    props[key] = self.schema(q, prefix)
                    if not opt: req.append(key)
                own['properties'] = props
                if req: own['required'] = req
            elif k == 'required' or k == 'facets' or k == 'xml':
                if k == 'xml': own['xml'] = v
            elif k.startswith('('): own['x-' + k.strip('()').replace('.', '-')] = v
            elif k == 'repeat': out = {'type': 'array', 'items': out} if v else out
            else: own['x-facet-' + k] = v; notes.append(f'facet {k}: kept as an extension, check it in the route if it carries a rule')
        inherits = '$ref' in out or 'allOf' in out
        if not inherits: return {**out, **own}
        if not own: return out
        if set(own) & {'properties', 'required'}: own = {'type': 'object', **own}
        return {'allOf': [*(out.get('allOf') or [out]), own]}

    def example(self, v, k='example'):
        if k == 'examples': v = next(iter(v.values() if isinstance(v, dict) else v), None)
        if isinstance(v, dict) and 'value' in v and set(v) <= {'value', 'strict', 'displayName', 'description'}: v = v['value']
        if isinstance(v, str) and v.strip()[:1] in ('{', '['):
            try: return json.loads(v)
            except ValueError: pass
        return str(v) if isinstance(v, Raw) else v

    # --- traits and resourceTypes ---
    def subst(self, node, params):
        def one(m):
            name, *funcs = [x.strip() for x in m[1].split('|')]
            if name not in params: fail(f'parameter <<{name}>> was not provided')
            v = str(params[name])
            for f in funcs:
                f = f.lstrip('!'); w = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', v).replace('-', ' ').replace('_', ' ').split()
                v = {'singularize': lambda: re.sub(r'ies$', 'y', v) if v.endswith('ies') else re.sub(r'(ss|x|ch|sh)es$', r'\1', v) if re.search(r'(ss|x|ch|sh)es$', v) else re.sub(r's$', '', v),
                     'pluralize': lambda: re.sub(r'y$', 'ies', v) if re.search(r'[^aeiou]y$', v) else v + ('es' if re.search(r'(s|x|ch|sh)$', v) else 's'), 'uppercase': v.upper, 'lowercase': v.lower,
                     'lowercamelcase': lambda: w[0].lower() + ''.join(x.title() for x in w[1:]), 'uppercamelcase': lambda: ''.join(x.title() for x in w), 'lowerunderscorecase': lambda: '_'.join(w).lower(),
                     'upperunderscorecase': lambda: '_'.join(w).upper(), 'lowerhyphencase': lambda: '-'.join(w).lower(), 'upperhyphencase': lambda: '-'.join(w).upper()}[f]()
            return v
        rx = re.compile(r'<<\s*([^>]+?)\s*>>')
        if isinstance(node, dict): return {(rx.sub(one, k) if isinstance(k, str) else k): self.subst(v, params) for k, v in node.items()}
        if isinstance(node, list): return [self.subst(x, params) for x in node]
        if isinstance(node, str):
            m = rx.fullmatch(node.strip())
            if m and '|' not in m[1] and m[1] in params: return params[m[1]]
            return type(node)(rx.sub(one, node))
        return node

    def merge(self, base, own):
        """The closest value wins; lists are appended, dictionaries are merged."""
        out = copy.deepcopy(base)
        for k, v in own.items():
            bk = k if k in out else f'{k}?' if f'{k}?' in out else k[:-1] if str(k).endswith('?') and k[:-1] in out else None
            if bk is not None and isinstance(out[bk], dict) and isinstance(v, dict): out[k] = self.merge(out.pop(bk) if bk != k else out[bk], v)
            elif bk is not None and isinstance(out[bk], list) and isinstance(v, list): out[k] = out[bk] + [x for x in v if x not in out[bk]]
            elif v is not None or bk is None: out.pop(bk, None) if bk else None; out[k] = v
        return out

    def apply(self, kind, uses, params, target):
        # A library names its own types without a prefix: the prefix is restored.
        for u in reversed(aslist(uses)):
            name, extra = (u, {}) if isinstance(u, str) else next(iter(u.items()))
            d = copy.deepcopy(self.lookup(kind, name)); prefix = name.rpartition('.')[0]
            d = self.subst(d, {**params, **(extra or {})})
            if prefix: d = self.requalify(d, prefix + '.')
            d.pop('usage', None)
            if kind == 'resourceTypes' and d.get('type'): d = self.apply(kind, d.pop('type'), params, d)
            if kind == 'resourceTypes':
                d = {k[:-1] if k.endswith('?') and k[:-1] in METHODS else k: v for k, v in d.items() if not (k.endswith('?') and k[:-1] in METHODS and k[:-1] not in target)}
            target = self.merge(d, target)
        return target

    def requalify(self, node, p):
        if isinstance(node, dict): return {k: (re.sub(r'\b[A-Za-z_][\w-]*\b', lambda m: p + m[0] if p + m[0] in self.types else m[0], v) if k in ('type', 'schema', 'items') and isinstance(v, str) else self.requalify(v, p)) for k, v in node.items()}
        return [self.requalify(x, p) for x in node] if isinstance(node, list) else node

    # --- ressources ---
    def params(self, d, where):
        out = []
        for n, p in (d or {}).items():
            opt = n.endswith('?'); p = p if isinstance(p, dict) else ({'type': p} if p else {})
            if re.fullmatch(r'/.*/', n): lost.append(f'pattern parameter {n} in {where}'); continue
            req = p.get('required', where == 'path' or (not opt if self.v == '1.0' else False)); name = n[:-1] if opt else n
            s = self.schema({k: v for k, v in p.items() if k not in ('required', 'description')})
            x = {'name': name, 'in': where, 'required': bool(req) or where == 'path', 'schema': s}
            if p.get('description'): x['description'] = p['description']
            if s.get('type') == 'array' and where == 'query': x['explode'] = True
            out.append(x)
        return out

    def content(self, b):
        media = aslist(self.r.get('mediaType')) or ['application/json']
        if b is None: return {}
        if isinstance(b, str) or not any('/' in str(k) for k in b): b = {m: b for m in media}
        out = {}
        for m, d in b.items():
            if d is None: out[m] = {}; continue
            d = {'type': d} if isinstance(d, str) else dict(d)
            if d.get('formParameters'): d = {'properties': d['formParameters']}
            ex = d.pop('example', None); exs = d.pop('examples', None); x = {'schema': self.schema(d)} if d else {}
            if ex is not None: x['example'] = self.example(ex)
            if exs: x['examples'] = {k: {'value': self.example(v)} for k, v in (exs.items() if isinstance(exs, dict) else enumerate(exs))}; x['examples'] = {str(k): v for k, v in x['examples'].items()}
            out[m] = x
        return out

    def responses(self, d):
        out = {}
        for code, r in (d or {}).items():
            r = r or {}; x = {'description': str(r.get('description') or 'Response ' + str(code)).strip()}
            c = self.content(r['body']) if r.get('body') is not None else {}
            if c: x['content'] = c
            h = self.params(r.get('headers'), 'header')
            if h: x['headers'] = {p['name']: {'required': p['required'], 'schema': p['schema']} for p in h}
            out[str(code)] = x
        return out or {'200': {'description': 'Response not described in the contract'}}

    def opid(self, m, path, op):
        words = [w for w in re.split(r'[^A-Za-z0-9]+', re.sub(r'\{([^}]+)\}', r'by \1', path)) if w]
        base = m + ''.join(w[0].upper() + w[1:] for w in words) or m; i, n = base, 2
        while i in self.ids: i = f'{base}{n}'; n += 1
        self.ids.add(i); return i

    def resource(self, path, d, paths, inherited, seg):
        d = dict(d or {}); clean = re.sub(r'\{ext\}', '', path)
        name = next((s for s in reversed(clean.split('/')) if s and not s.startswith('{')), '')
        base = {'resourcePath': clean, 'resourcePathName': name}
        subs = {k: d.pop(k) for k in list(d) if str(k).startswith('/')}
        if d.get('type'): d = self.apply('resourceTypes', d.pop('type'), base, d)
        here = inherited + self.params({**{v: None for v in re.findall(r'\{([^}]+)\}', seg) if v not in ('version', 'ext')}, **(d.get('uriParameters') or {})}, 'path')
        ops = {}
        for m in METHODS:
            if m not in d: continue
            op = self.apply('traits', [*aslist(d.get('is')), *aslist((d[m] or {}).get('is'))], {**base, 'methodName': m}, {k: v for k, v in (d[m] or {}).items() if k != 'is'})
            if m == 'connect': lost.append(f'CONNECT {clean}'); continue
            o = {'operationId': self.opid(m, clean, op)}
            if op.get('displayName'): o['summary'] = op['displayName']
            if op.get('description'): o['description'] = str(op['description'])
            ps = self.params(op.get('queryParameters'), 'query') + self.params(op.get('headers'), 'header')
            if op.get('queryString'):
                q = self.schema(op['queryString']); ps.append({'name': 'queryString', 'in': 'query', 'style': 'form', 'explode': True, 'schema': q}); notes.append(f'{m.upper()} {clean}: queryString rendered as a form-style object')
            if ps: o['parameters'] = ps
            if op.get('body') is not None:
                o['requestBody'] = {'required': True, 'content': self.content(op['body'])}
                if m in ('get', 'delete', 'head'): notes.append(f'{m.upper()} {clean} has a body: poorly supported by OpenAPI 3.0')
            o['responses'] = self.responses(op.get('responses'))
            sec = aslist(op.get('securedBy', d.get('securedBy', self.r.get('securedBy'))))
            if sec and any(s != 'null' and s is not None for s in sec):
                o['security'] = [{} if s in (None, 'null') else {(s if isinstance(s, str) else next(iter(s))).replace('.', '_'): list((s[next(iter(s))] or {}).get('scopes', [])) if isinstance(s, dict) else []} for s in sec]
                for s in sec:   # headers, parameters and responses described by the security scheme
                    if s in (None, 'null'): continue
                    by = (self.lookup('securitySchemes', s if isinstance(s, str) else next(iter(s))) or {}).get('describedBy') or {}
                    for c, r in self.responses(by.get('responses')).items() if by.get('responses') else (): o['responses'].setdefault(c, r)
            if op.get('protocols'): notes.append(f'{m.upper()} {clean}: protocols {op["protocols"]} is set on the gateway')
            for k, v in op.items():
                if str(k).startswith('('): o['x-' + k.strip('()').replace('.', '-')] = v
            ops[m] = o
        if ops: paths[clean] = {**({'parameters': here} if here else {}), **ops}
        for k, v in subs.items(): self.resource(path + k if k != '/' or not path else path + '/', v, paths, here, k)

    def security(self):
        out = {}
        def walk(lib, prefix):
            for k, s in self.named(lib, 'securitySchemes').items():
                t = s.get('type', ''); st = s.get('settings') or {}; by = s.get('describedBy') or {}
                if t == 'OAuth 2.0':
                    sc = {x: '' for x in aslist(st.get('scopes'))}; fl = {}; a, k2 = st.get('authorizationUri', ''), st.get('accessTokenUri', '')
                    for g in aslist(st.get('authorizationGrants')) or ['client_credentials']:
                        if g in ('authorization_code', 'code'): fl['authorizationCode'] = {'authorizationUrl': a, 'tokenUrl': k2, 'scopes': sc}
                        elif g in ('client_credentials', 'credentials'): fl['clientCredentials'] = {'tokenUrl': k2, 'scopes': sc}
                        elif g in ('password', 'owner'): fl['password'] = {'tokenUrl': k2, 'scopes': sc}
                        elif g in ('implicit', 'token'): fl['implicit'] = {'authorizationUrl': a, 'scopes': sc}
                        else: lost.append(f'OAuth 2.0, grant {g}')
                    x = {'type': 'oauth2', 'flows': fl}
                elif t == 'Basic Authentication': x = {'type': 'http', 'scheme': 'basic'}
                elif t == 'Digest Authentication': x = {'type': 'http', 'scheme': 'digest'}
                else:
                    if t == 'OAuth 1.0': lost.append('OAuth 1.0: sign the request in the route')
                    where = 'header' if by.get('headers') else 'query'; ps = by.get('headers') or by.get('queryParameters') or {'Authorization': None}
                    if len(ps) > 1: notes.append(f'security {k}: several fields ({", ".join(ps)}), only the first is described as a key')
                    x = {'type': 'apiKey', 'in': where, 'name': next(iter(ps)).rstrip('?')}
                if s.get('description'): x['description'] = s['description']
                out[(prefix + k).replace('.', '_')] = x
            for k, l in (lib.get('uses') or {}).items(): walk(l or {}, prefix + k + '.')
        walk(self.r, ''); return out

    def run(self):
        r = self.r; ver = str(r.get('version', '1.0.0')); paths = {}
        for k in [k for k in r if str(k).startswith('/')]: self.resource(k, r[k], paths, [], k)
        for n in list(self.types): self.ref(n)
        base = r.get('baseUri'); base = base.get('value') if isinstance(base, dict) else base; out = {'openapi': '3.0.3', 'info': {'title': r.get('title') or 'API', 'version': ver}}
        if r.get('description'): out['info']['description'] = str(r['description'])
        if r.get('documentation'): out['info']['description'] = '\n\n'.join([out['info'].get('description', ''), *(f"## {d['title']}\n\n{d['content']}" for d in r['documentation'])]).strip()
        if base:
            base = base.replace('{version}', ver); vs = {v: {'default': str(((r.get('baseUriParameters') or {}).get(v) or {}).get('default', v))} for v in re.findall(r'\{([^}]+)\}', base)}
            out['servers'] = [{'url': base, **({'variables': vs} if vs else {})}]
        comp = {'schemas': self.done, 'securitySchemes': self.security()}
        # a discriminator without an explicit mapping breaks validators: write the table
        for n, s in self.done.items():
            disc = s.get('discriminator') or next((x.get('discriminator') for x in s.get('allOf', []) if x.get('discriminator')), None)
            if disc: disc['mapping'] = {(next((x.get('x-discriminator-value') for x in [k, *k.get('allOf', [])] if x.get('x-discriminator-value')), m)): f'#/components/schemas/{m}' for m, k in self.done.items() if m == n or {'$ref': f'#/components/schemas/{n}'} in k.get('allOf', [])}
        return {**out, 'paths': paths, 'components': {k: v for k, v in comp.items() if v}}


def normalize(doc):
    if str(doc.get('swagger', '')).startswith('2'): fail('OpenAPI 2.0: convert to 3.0 first (npx swagger2openapi), then run again')
    c = Converter({}, '1.0')
    for p, ops in doc.get('paths', {}).items():
        for m, o in ops.items():
            if m in METHODS and o.get('operationId'): c.ids.add(o['operationId'])
    for p, ops in doc.get('paths', {}).items():
        for m, o in ops.items():
            if m in METHODS and not o.get('operationId'): o['operationId'] = c.opid(m, p, o); notes.append(f"operationId added: {m.upper()} {p} -> {o['operationId']}")
    return doc


def main():
    if len(sys.argv) != 3: fail(__doc__)
    src, out = Path(sys.argv[1]), Path(sys.argv[2]); head = src.read_text(encoding='utf-8-sig').lstrip().splitlines()[0]
    m = re.match(r'#%RAML\s+(0\.8|1\.0)\s*(\w+)?', head)
    if m:
        raml = load(src)
        if m[2] in ('Overlay', 'Extension'):
            master = load(src.parent / raml.pop('extends')); raml = Converter({}, '1.0').merge(master, raml)
        elif m[2]: fail(f'{src.name} is a {m[2]} fragment: give the main contract')
        if m[1] == '0.8':
            notes.append('RAML 0.8: parameters are optional by default')
            for k in ('traits', 'resourceTypes', 'schemas', 'securitySchemes'):
                if isinstance(raml.get(k), list): raml[k] = {a: b for d in raml[k] for a, b in d.items()}
        doc = Converter(raml, m[1]).run()
    else: doc = normalize(load_yaml(src))
    class D(yaml.SafeDumper):
        def ignore_aliases(self, data): return True
    D.add_representer(Raw, lambda d, s: d.represent_str(str(s)))
    out.parent.mkdir(parents=True, exist_ok=True); out.write_text(yaml.dump(doc, Dumper=D, allow_unicode=True, sort_keys=False, width=140), encoding='utf-8')
    dec = out.parent / 'decisions.yaml'; dec = load_yaml(dec) or [] if dec.exists() else []
    for n in dict.fromkeys(notes): print('note: ' + n)
    ids = [o['operationId'] for p in doc['paths'].values() for k, o in p.items() if k in METHODS]; print(f"{len(doc['paths'])} paths, {len(ids)} operations, {len((doc.get('components') or {}).get('schemas') or {})} schemas")
    gate([f'loss: {x}' for x in dict.fromkeys(lost) if x not in dec] + ([] if len(ids) == len(set(ids)) else ['duplicate operationId']), str(out))


main()
