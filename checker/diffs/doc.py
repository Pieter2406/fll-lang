"""A spec as sections with items (Doc) that can be found, added and taken away, the fields of an item, and the hash of a spec."""
import hashlib, json, re
import fllc, reader
from .lines import IncError, SETTING, _code, _entry, _words, conjuncts, norm, relations, setting_parts, strip_comment
from .terms import definition_of, term_canonical


KINDS = {'rule': 'rules', 'invariant': 'invariants', 'promise': 'promises', 'axiom': 'axioms',
         'obligation': 'obligations', 'term': 'glossary', 'command': 'commands', 'query': 'queries', 'refusals': 'refusals'}
SECTION_ORDER = ['context', 'uses', 'publishes', 'glossary', 'settings', 'refusals', 'commands', 'rules', 'invariants', 'promises',
                 'obligations', 'axioms', 'queries']
ID_SECTIONS = ('rules', 'invariants', 'promises', 'axioms', 'obligations')


class Doc:
    """A .fll file as sections of items. An item is its first line plus deeper (continuation) lines.
    Items keep their raw lines (and comments), so an untouched part of the file is written back as it was."""

    def __init__(self, text):
        if fllc.is_old(text):
            raise IncError(fllc.OLD_FORM)
        self.preamble, self.sections = [], []           # sections: [name, header_rest, [item]]
        cur = None
        for raw in text.rstrip('\n').split('\n'):
            line = strip_comment(raw)
            head = line.split()[0] if line.strip() else ''
            if line.strip() and not raw.startswith(' ') and head in fllc.SECTIONS:
                cur = [head, raw[len(head):].rstrip(), []]
                self.sections.append(cur)
                continue
            if cur is None:
                self.preamble.append(raw)
                continue
            items = cur[2]
            if not line.strip():
                if items:
                    items[-1]['lines'].append(raw)
                else:
                    cur[1] += '\n' + raw                  # a comment or blank line right under the header
                continue
            ind = len(raw) - len(raw.lstrip())
            if not items or ind <= items[0]['indent']:
                items.append({'indent': ind, 'lines': [raw]})
            else:
                items[-1]['lines'].append(raw)
        many = [s for s in self.sections if s[0] == 'commands']
        for s in many[1:]:                                 # fllc reads them as one
            many[0][2] += [{'indent': many[0][2][0]['indent'] if many[0][2] else it['indent'], 'lines': it['lines']} for it in s[2]]
            self.sections.remove(s)
        self._blocks()
        for name, _, items in self.sections:
            if name in ('settings', 'refusals') and len(items) > 1:      # settings over several lines are one list
                items[:] = [{'indent': items[0]['indent'], 'lines': [l for it in items for l in it['lines']]}]
            for it in items:
                it['key'] = item_key(name, it)

    def _blocks(self):
        """a command with its rules under it. The command lines stay the items of `commands`; the rule lines become
        the items of a section `rules` that is not written as such: each rule knows its block and is written under it."""
        cs = self.section('commands')
        rules, heads = [], []
        for it in (cs[2] if cs else []):
            raw = it['lines']
            head = {'indent': it['indent'], 'lines': [raw[0]]}
            head['block'] = block_key(strip_comment(raw[0]).strip())
            heads.append(head)
            cur, open_, rind = head, strip_comment(raw[0]).count('(') > strip_comment(raw[0]).count(')'), None
            for l in raw[1:]:
                code = strip_comment(l)
                ind = len(l) - len(l.lstrip())
                if not code.strip():
                    cur['lines'].append(l)
                elif open_:                                 # the inputs of a command over several lines
                    head['lines'].append(l)
                    open_ = ' '.join(strip_comment(x) for x in head['lines']).count('(') > \
                            ' '.join(strip_comment(x) for x in head['lines']).count(')')
                elif rind is None or ind <= rind:
                    rind = ind if rind is None else rind
                    cur = {'indent': ind, 'lines': [l], 'block': head['block']}
                    rules.append(cur)
                else:
                    cur['lines'].append(l)
        if cs:
            cs[2][:] = heads
        self.sections.append(['rules', None, rules])

    def text(self):
        out = list(self.preamble)
        rules = self.section('rules')[2]
        for name, rest, items in self.sections:
            if rest is None:                              # the rules: written under their command
                continue
            out.append(name + rest)
            for it in items:
                out.extend(it['lines'])
                if name == 'commands':
                    for r in rules:
                        if r['block'] == it['block']:
                            out.extend(r['lines'])
        return '\n'.join(out).rstrip('\n') + '\n'

    def block(self, key, create=False):
        """the command line (or the line `a, b` of shared rules) with this key"""
        cs = self.section('commands', create=create)
        for it in (cs[2] if cs else []):
            if it.get('block') == key:
                return it
        if not create or not key.startswith('+'):
            return None
        ind = cs[2][0]['indent'] if cs[2] else 2
        it = {'indent': ind, 'lines': [' ' * ind + key[1:]], 'block': key, 'key': key}
        cs[2].append(it)
        return it

    def settle(self, key, it):
        """the blank lines that close a block stand after its last rule: `it` has just become that one"""
        rs = [r for r in self.section('rules')[2] if r['block'] == key]
        prev = rs[-2] if len(rs) > 1 else self.block(key)
        if rs and rs[-1] is it and prev is not None:
            tail = []
            while len(prev['lines']) > 1 and not prev['lines'][-1].strip():
                tail.insert(0, prev['lines'].pop())
            it['lines'] += tail

    def unsettle(self, key, it):
        """`it` is about to leave its block: when it is the last one, the closing blank lines go to the one before"""
        rs = [r for r in self.section('rules')[2] if r['block'] == key]
        if rs and rs[-1] is it:
            prev = rs[-2] if len(rs) > 1 else self.block(key)
            while len(it['lines']) > 1 and not it['lines'][-1].strip() and prev is not None:
                prev['lines'].append(it['lines'].pop())

    def section(self, name, create=False):
        for s in self.sections:
            if s[0] == name:
                return s
        if not create:
            return None
        s = [name, '', []]
        at = len(self.sections)                       # keep FLL's usual section order
        for i, (n, _, _) in enumerate(self.sections):
            if n in SECTION_ORDER and SECTION_ORDER.index(n) > SECTION_ORDER.index(name):
                at = i
                break
        self.sections.insert(at, s)
        return s

    def find(self, key):
        for name, _, items in self.sections:
            for it in items:
                if it['key'] == key:
                    return name, items, it
        return None

    def keys(self):
        return {it['key'] for _, _, items in self.sections for it in items if it['key']}

    def named(self, section):
        """the names in one section: its terms, its commands"""
        return {it['key'] for name, _, items in self.sections if name == section for it in items if it['key']}

    def canonical(self):
        """order-free form: two specs are equal when every section holds the same items"""
        out, lists = {}, {}
        for name, rest, items in self.sections:
            if name in ('uses', 'publishes'):             # lists of words: no order, and no layout
                got, _ = _words(self, [name, rest, items])
                had = lists.setdefault(name, [])              # the words of all its lines `uses`, when there are more
                if got is None:                           # a list that cannot be read: as it is written
                    had += (strip_comment(l).strip() for l in [(rest or '').split('\n')[0]] + [l for it in items for l in it['lines']]
                                       if strip_comment(l).strip())
                elif name == 'uses':
                    had += {f'{n}: {w}' if w else n for n, ws in got for w in (ws or [''])}
                else:
                    had += (_entry(w, sorted(fs)) for w, fs in got.items())
                out[name] = sorted(set(had))
                continue
            d = out.setdefault(name, {'_head': norm(' '.join(strip_comment(l) for l in (rest or '').split('\n')))})
            for i, it in enumerate(items):
                t = item_text(it)
                if name == 'glossary' and it['key']:      # the fields, values and meanings of a term have no order
                    t = term_canonical(it)
                elif name == 'settings':
                    t = ', '.join(sorted(norm(p.text) for p in setting_parts(it)))
                    t += ''.join(f'; {r}' for r in sorted(r for _, r in relations(it)))
                w = fields_of(name, it).get('when') if name == 'rules' else None
                if w:                                  # the parts of a condition have no order
                    t = t[:w[1]] + ' and '.join(sorted(conjuncts(w[0]))) + t[w[2]:]
                d[(it['block'] + ' ' if name == 'rules' else '') + (it['key'] or f'_{i}')] = t
        return out


def block_key(first):
    """`land(…)` is the block land; `approve, reject` is the block of the rules those commands share"""
    m = re.match(r'(\w+)\(', first)
    return m.group(1) if m else '+' + ', '.join(c.strip() for c in first.split(','))


def item_text(it):
    """the item on one line, without its comments; what stands between quotes keeps its spaces"""
    return reader.outside_quotes(' '.join(strip_comment(l) for l in it['lines']), lambda t: re.sub(r'\s+', ' ', t)).strip()


def item_key(section, it):
    first = strip_comment(it['lines'][0]).strip()
    if section == 'rules':                                 # the id stands at the end, between brackets
        m = re.match(r'apply (\w+)\((\w+)\)$', first)
        if m:
            return f'{m.group(1)}({m.group(2)})@{it["block"]}'
        m = re.search(r'\[(\w+)(?: \w+)?\]$', item_text(it))
        return m.group(1) if m else None
    if section == 'commands' and it.get('block', '').startswith('+'):
        return it['block']
    if section in ID_SECTIONS:
        m = re.match(r'(\w+)', first)
        return m.group(1) if m else None
    if section == 'glossary':
        m = re.match(r'([A-Z][A-Za-z]*(?: [A-Za-z]+)*?)(?: +is +a +Person)? *:', first)
        return m.group(1) if m else None
    if section in ('commands', 'queries'):
        m = re.match(r'(\w+)', first)
        return m.group(1) if m else None
    return section if section in ('settings', 'refusals') else None


def says_undo(it):
    """is this rule a line `undone by …`? It is a promise about two commands, and changes nothing itself"""
    return item_text(it).startswith('undone ')


def spec_hash(text):
    return hashlib.sha256(Doc(text).text().encode()).hexdigest()[:12] if text else ''


def canonical_hash(doc):
    return hashlib.sha256(json.dumps(doc.canonical(), sort_keys=True).encode()).hexdigest()[:12]


SIMPLE = re.compile(r'(?P<id>\w+)\s+(?P<rank>\w+)\s+(?P<text>.*)$')
TERM = re.compile(r'(?P<id>[A-Z][A-Za-z]*(?: [A-Za-z]+)*?)(?: +is +a +Person)? *:\s*(?P<definition>[^\n]*)$')


def under_fields(t):
    """the fields of a rule line: requires (+ if), when (of a `refuses` rule), then, unless, reason, rank (of `undone by …` only that)"""
    m = re.match(r'(requires|refuses|then|undone)\s+(.*?)\s*\[(\w+)(?: (\w+))?\]$', t)
    if not m:
        return {}
    form, (a, b) = m.group(1), m.span(2)
    out = {'rank': (m.group(4) or 'functional',) + (m.span(4) if m.group(4) else (m.end(3), m.end(3)))}
    body = t[a:b]
    if form == 'undone':
        return out
    if form == 'then':
        out['then'] = (body, a, b)
        return out
    end = re.search(r'(?:^|\s)(else|as) (\w+)$', body)
    if not end:
        return {}
    out['reason'] = (end.group(2), a + end.start(2), a + end.end(2))
    body = body[:end.start()]
    um = re.search(r'(?:^|\s)unless (\w+)$', body)
    if um:
        out['unless'] = (um.group(1), a + um.start(1), a + um.end(1))
        body = body[:um.start()]
    if form == 'refuses':
        out['when'] = (body.strip(), a, a + len(body.rstrip()))
        return out
    i = fllc.top_find(body, 'if')
    need = body if i < 0 else body[:i]
    out['requires'] = (need.strip(), a, a + len(need.rstrip()))
    if i >= 0:
        g = body[i + 4:]
        out['if'] = (g.strip(), a + i + 4, a + i + 4 + len(g.rstrip()))
    return out


def fields_of(section, it):
    """{field: (value, start, end)} with start/end positions in item_text(it)"""
    t = item_text(it)
    if section == 'rules':
        return under_fields(t)
    if section in ID_SECTIONS:
        m = SIMPLE.match(t)
    elif section == 'glossary':
        m = TERM.match(definition_of(it))
    elif section == 'settings':
        return {m.group(1): (m.group(2), m.start(2), m.end(2)) for m in SETTING.finditer(t) if m.group(1) in {p.text.split()[0] for p in setting_parts(it)}}
    elif section == 'queries':                               # what is asked with it, and what it gives
        m = QUERY.match(t)
        return {k: (m.group(k), *m.span(k)) for k in ('inputs', 'gives') if m.group(k) is not None} if m else {}
    elif section == 'refusals':
        return {'order': (t, 0, len(t))}
    elif section == 'commands':                              # what goes in, and who may give it
        m = HEAD.match(t)
        return {'inputs': (m.group(1), *m.span(1)), 'by': (m.group(2) or '', *(m.span(2) if m.group(2) else (len(t), len(t))))} if m else {}
    else:
        m = None
    if not m:
        return {}
    return {k: (v, m.start(k), m.end(k)) for k, v in m.groupdict().items() if v is not None and k != 'id'}


def set_text(it, new_full, old_val, new_val):
    """write a changed item back: replace inside one raw line when the old value sits in one line, else re-flow"""
    hits = [i for i, l in enumerate(it['lines']) if old_val and l.count(old_val) == 1]
    if len(hits) == 1 and sum(l.count(old_val) for l in it['lines']) == 1:
        i = hits[0]
        it['lines'][i] = it['lines'][i].replace(old_val, new_val)
        if item_text(it) == norm(new_full):
            return
    last = max(i for i, l in enumerate(it['lines']) if strip_comment(l).strip())
    notes = [l[len(strip_comment(l)):].strip() for l in it['lines'][:last + 1]]           # the remarks of lines that become one, and what stands below it
    it['lines'] = [' ' * it['indent'] + new_full] + [' ' * (it['indent'] + 2) + n for n in notes if n] + it['lines'][last + 1:]


QUERY = re.compile(r'\w+(?:\((?P<inputs>[^()]*)\))?\s+gives\s+(?P<gives>.*)$')
HEAD = re.compile(r'\w+\(\s*(.*?)\s*\)(?:\s+by\s+(.+?))?\s*$')      # what goes into a command, and who may give it


def _set_head(it, field, new):
    """`set book.inputs`, `set book.by`: only the inputs or roles that differ change, so that the lines keep their comments"""
    lines, was = it['lines'], list(it['lines'])
    s, at = _code(lines, range(len(lines)))
    m = HEAD.match(s)
    k = 1 if field == 'inputs' else 2
    split = lambda t: [x.strip() for x in fllc.split_top(t) if x.strip()]
    end = lambda i: (at[i - 1][0], at[i - 1][1] + 1)
    more = split(new)
    if field == 'by' and not (m.group(2) and more):         # `by` comes, or goes
        a = b = len(s[:m.end(2) if m.group(2) else m.end()].rstrip())
        a = s.index(')', m.end(1)) + 1
        text = f' by {", ".join(more)}' if more else ''
    else:
        old, i = [], m.start(k)
        for x in split(m.group(k)):
            i = s.index(x, i)
            old.append((x, i, i + len(x)))
            i += len(x)
        names = [x for x, _, _ in old]
        p = next((i for i, (x, y) in enumerate(zip(names, more)) if x != y), min(len(names), len(more)))
        q = next((i for i, (x, y) in enumerate(zip(names[p:][::-1], more[p:][::-1])) if x != y), min(len(names), len(more)) - p)
        gone, come = old[p:len(old) - q], ', '.join(more[p:len(more) - q])
        if gone and come:
            a, b, text = gone[0][1], gone[-1][2], come
        elif gone:                                          # with the comma before it, or else the one after it
            a, b, text = (old[p - 1][2], gone[-1][2], '') if p else (gone[0][1], old[len(gone)][1] if q else gone[-1][2], '')
        elif p:
            a = b = old[p - 1][2]
            text = ', ' + come if come else ''
        else:
            a = b = old[0][1] if old else s.index('(') + 1
            text = come + (', ' if old and come else '')
    (i, x), (j, y) = (end(a) if a == b or a == 0 or s[a - 1] != ' ' else at[a]), end(b)
    notes = [l[len(strip_comment(l)):].strip() for l in lines[i:j]]      # comments of lines that become one
    lines[i:j + 1] = [lines[i][:x] + text + lines[j][y:]] + [' ' * (it['indent'] + 2) + n for n in notes if n]
    got = fields_of('commands', it)
    if any(c in new for c in '()#') or not got or split(got[field][0]) != more \
            or got['inputs' if field == 'by' else 'by'][0] != (fields_of('commands', dict(it, lines=was))['inputs' if field == 'by' else 'by'][0]):
        it['lines'] = was
        raise IncError(f'set {it.get("block") or it.get("key")}.{field}: "{new}" cannot stand there')
