"""The model of a spec: what the file says, with its words looked up. Nothing here proves anything."""
import os, re
import reader
from core.hints import like, told
from reader import SpecError
from core.contexts import KERNEL, find_context, join_terms, link
from core.texts import one_word


RANKS = ['technical', 'functional', 'business', 'invariant', 'mandatory']   # low -> high
NEW_RANK = {'integrity': 'invariant'}      # a spec says "integrity" for the rank the checker calls "invariant"
OLD_FORM = ('this spec is written in the v0.3 notation (a section "rules" with "<id> <rank> <command> rejects … when …"). '
            'Since v0.4 every rule stands under its command (requires … else …, refuses … as …, then …). '
            'How a rule is written: language-v0.4.md, section 2: fll guide language 2')


def is_old(text):
    return any(re.match(r'rules\b', l) for l in text.split('\n'))


def load_templates(path=None):
    """the rule templates, written in FLL in kernel/templates.fll"""
    path = path or os.path.join(KERNEL, 'templates.fll')
    with open(path, encoding='utf-8') as f:
        got = reader.file(f.read())
    if got.wrong:
        raise SpecError('kernel/templates.fll:%d:%d: %s' % got.wrong[0])
    return {(name, param): t for name, param, t in got.templates}


TEMPLATES = load_templates()


class Spec:
    """what a spec says, as the checker works with it. The grammar has read it (reader.py); here its words are looked up. The
    conditions stay as text in the model (`cond`, `need`, `then`, `body`): who needs their parts asks reader.py for them."""
    def __init__(self, text, path=None):
        self.findings = []      # (level, code, message)   level: error | warn | info | ok
        if is_old(text):
            raise SpecError(OLD_FORM)
        wrong = self._syntax(text)
        linked = link(text, path, self.findings)
        text, self.multiword = join_terms(linked)
        self.text, f = text, reader.file(text)
        if not wrong:
            self._syntax(text)                             # what came in from another spec
        self.context, self.publishes, self.values = f.context or '?', f.publishes, dict(f.settings)
        self.terms, self.roles, self.preds, self.records, self.funcs = {}, {}, [], {}, {}
        self.says = []                         # the lines that say what a word means or gives, as they are written, each with its term
        self.settings, self.list_settings, self.relations = {}, set(), f.relations      # relations: `where minimum ≤ maximum`
        self.commands, self.rules, self.queries = {}, [], f.queries
        self.undone = []                       # the lines `undone by …` of the commands: they change nothing, they are proved (core/undone.py)
        self._glossary(f.entries)
        self.refusals = f.refusals             # which reason comes first when several hold; empty: the spec does not say
        self._settings(f.settings)
        self._commands(f.commands)
        self.invariants, self.promises, self.axioms, self.obligations = [self._statements(sec, f.statements[sec])
                                                                         for sec in ('invariants', 'promises', 'axioms', 'obligations')]
        self._order()
        self._publishes()                      # (obligations: what this context hands down to every context that uses it)
        self.uses = list(dict.fromkeys(u for u, _ in f.uses))
        self.inherited = []
        for u in self.uses:
            src = find_context(u, path)
            if src is None:
                if any(f'uses {u}, ' in m for _, _, m in self.findings):          # said when its words were looked up
                    pass
                elif path or u.startswith('Kernel.'):
                    self.f('error', 'L1', f'uses {u}, but there is no spec of context {u} near this one')
                else:
                    self.f('warn', 'O1', f'uses {u}, but no spec of context {u} was found next to this one')
                continue
            if u.startswith('Kernel.'):            # nothing to hand down: its words are taken by name, its templates always there
                continue
            try:
                with open(src, encoding='utf-8') as g:
                    other = Spec(g.read())
            except SpecError as e:
                raise SpecError(f'{os.path.relpath(src)} (used as {u}): {e}')
            for o in other.obligations:
                a = dict(o, id=f'{u}.{o["id"]}', inherited=u)
                self.inherited.append(a)
                if o['kind'] == 'build':         # not visible in a behaviour spec: infra checks it on the repo
                    self.f('info', 'O3', f'{a["id"]} (build obligation from {u}): checked on this app\'s repo, not judged here')
                else:
                    self.axioms.append(a)        # judged against THIS spec, like its own axioms

    def f(self, level, code, msg):
        self.findings.append((level, code, msg))

    def _syntax(self, text):
        """the mistakes against the grammar; what they stand in is left out of the model"""
        f = reader.file(text)
        if not f.readable:
            raise SpecError('line %d, column %d: %s' % (told(f.wrong, text)[-1] if f.wrong else (1, 1, 'this is no spec')))
        for n, c, m in told(f.wrong, text):
            self.f('error', 'SY', f'line {n}, column {c}: {m}: {text.split(chr(10))[n - 1].strip()[:80]}')
        return f.wrong

    def _publishes(self):
        """`publishes Contact(name)`: the words other contexts may use, and the fields of a thing they may read (L4)"""
        public = {one_word(n): f for n, f in self.publishes.items()}
        for T, fields in public.items():
            d = self.terms.get(T)
            if d is None or d.get('from'):
                self.f('error', 'L4', f'publishes {T}, ' + ('which is not a word of this glossary' if d is None else
                                      f'but that is a word of {d["from"]}: who needs it takes it there'))
                continue
            for f in fields:
                ft = d['fields'].get(f)
                if ft is None:
                    self.f('error', 'L4', f'publishes {T}({f}), but {T} has no field {f}')
                elif ft['k'] == 'ref' and ft['T'] != 'Person' and ft['T'] not in public:
                    self.f('error', 'L4', f'publishes {T}({f}), which holds a {ft["T"]}: publish {ft["T"]} too')
            if not d['person'] and not d['fields']:
                self.f('error', 'L4', f'publishes {T}, but {T} has no fields here, so nothing can be a {T}')

    def _glossary(self, entries):
        for e in entries:
            name, fields = e['name'], {}
            person = e['person'] or name == 'Person'
            if not person and re.match(r"(a|any other) Person\b(?!['’])", e['def']):      # until 0.5 these words made it one
                self.f('error', 'G8', f'{name} is no person yet: only `{name} is a Person: …` says so, never the words of its definition. '
                                      f'Write `{name} is a Person: someone …`')
            for m in e['says']:
                word = f'{m["function"]}()' if 'function' in m else f'"is {m["word"].lower()}"'
                twice = [x['term'] for x in self.says if ('function' in x) == ('function' in m)
                         and (x['function'] == m['function'] if 'function' in m else x['word'].lower().split() == m['word'].lower().split())]
                if twice:                      # only one of the two would be read, whatever it is asked of
                    self.f('error', 'G7', f'the glossary says twice what {word} is, under {twice[0]} and under {name}: one of the two needs another name')
                self.says.append({**m, 'term': name})
                if 'function' in m:
                    self.funcs[m['function']] = {'params': m['params'], 'how': m['how'], 'body': m['body'], 'term': name}
                else:
                    self.preds.append((m['param'], m['word'].lower().split(), m['body'], name))
            for f, t, _ in e['fields']:
                if f in fields:
                    self.f('error', 'G7', f'{name} has two fields called {f}')
                fields[f] = dict(t)
            if name in self.terms:
                self.f('error', 'G7', f'the glossary has two terms called {name}')
            origin = e['from']                 # written by link(): the word of another context
            self.terms[name] = {'def': e['def'], 'fields': fields, 'person': person, **({'from': origin} if origin else {})}
            if fields or origin and not person:
                self.records[name] = self.terms[name]
            elif person:
                self.roles[name] = self.terms[name]
        if not self.terms:
            self.f('error', 'G0', 'no glossary')
        self.trees = {}                        # record -> its tree field
        for T, d in self.records.items():
            for f, ft in d['fields'].items():
                if not ft.get('tree'):
                    continue
                if ft['k'] != 'ref' or ft['T'] != T or not ft.get('opt') or d['person']:
                    self.f('error', 'G6', f'{T}.{f}: a tree field is written "{f} optional {T} tree" '
                                          f'(the {T} it is inside, none at the top), on a term that is not a person')
                elif T in self.trees:
                    self.f('error', 'G6', f'{T} has two tree fields ({self.trees[T]}, {f}): "inside" would be unclear')
                else:
                    self.trees[T] = f

    def _ftype(self, toks, part):
        """the type that these words write"""
        try:
            return reader.type_of(' '.join(toks))
        except SpecError:
            self.f('error', 'G2', f'unknown field type "{" ".join(toks)}" in "{part}"' + like(' '.join(toks), [*self.records, *reader.SCALAR]))
            return {'k': 'int', 'opt': False}

    def _settings(self, settings):
        for n, v in settings:
            a, _, b = v.replace('-', ':').partition(':')
            if v.startswith('['):
                self.list_settings.add(n)
            else:                              # 30, 09:00 or 03-31
                self.settings[n] = {'default': int(a) * (60 if ':' in v else 100) + int(b) if b else int(a), 'clock': ':' in v}

    def reasons(self):
        """every reason that some command may give"""
        return {r['reason'] for r in self.rules if r['kind'] == 'reject'} | {'forbidden' for c in self.commands.values() if c['roles']}

    def _order(self):
        """`refusals`: each is a reason that some command gives, once; and every reason has its place"""
        if not self.refusals:
            return
        given = self.reasons()
        for r in dict.fromkeys(self.refusals):
            if r not in given:
                self.f('error', 'S10', f'refusals: no command is refused with {r}' + (like(r, given) or self._out(r)))
            elif self.refusals.count(r) > 1:
                self.f('error', 'S10', f'refusals: {r} stands twice')
        if left := sorted(given - set(self.refusals)):
            self.f('warn', 'S10', f'refusals: {", ".join(left)} {"has" if len(left) == 1 else "have"} no place in the order, so any reason may be given with {"it" if len(left) == 1 else "them"}')

    def _out(self, r):
        """how a story takes a reason out of the order when the last rule that gave it goes"""
        k = self.refusals.index(r)
        side, by = ('before', self.refusals[k + 1]) if k + 1 < len(self.refusals) else ('after', self.refusals[k - 1])
        return f'. A story that takes the last such rule away also says: remove from refusals: {r} {side} {by}' if by != r else ''

    def first(self, reasons):
        """(the reasons that may be given when all of these hold, those that stand behind them). Without an order every one may be given"""
        placed = [r for r in self.refusals if r in reasons]
        front = {r for r in reasons if r not in self.refusals} | set(placed[:1])
        return sorted(front), sorted(set(reasons) - front)

    def rank_word(self, rank):
        """a rank as a spec writes it"""
        return {v: k for k, v in NEW_RANK.items()}.get(rank, rank)

    def _commands(self, commands):
        """every command with its rules under it"""
        shared = []
        for cmd, inputs, roles, rules in commands:
            if inputs is None:                                 # `approve, reject`: rules these commands share
                shared.append((cmd, rules))
                continue
            names = [n for _, n, *_ in inputs]
            for mark, n, typ, T, _ in inputs:
                if mark == 'new' and n != 'id':
                    self.f('error', 'S1', f'{cmd}: the new {T} is called id: "new {T} id"')
            if cmd in self.commands:
                self.f('error', 'S1', f'two commands are called {cmd}')
            for n in sorted({n for n in names if names.count(n) > 1}):
                self.f('error', 'S1', f'{cmd}: two inputs are called {n}')
            self.commands[cmd] = {'args': [(n, typ) for _, n, typ, *_ in inputs], 'roles': roles,
                                  'shapes': {n: shape for _, n, _, _, shape in inputs if shape}}
            for mark, n, typ, T, _ in inputs:
                if mark:
                    self._apply('Unique' if T else 'Exists', T or self._known(n, typ), cmd, f'{mark + " " + T if T else mark} {n} in {cmd}(…)')
            self._rules([cmd], rules)
        for cmds, rules in shared:
            for c in cmds:
                if c not in self.commands:
                    self.f('error', 'S2', f'rules for "{c}", which is not a command (a command is written name(inputs))')
            self._rules([c for c in cmds if c in self.commands], rules)
        order = {c: i for i, c in enumerate(self.commands)}       # the rules of a command stand together, as written
        self.rules.sort(key=lambda r: order.get(r['cmd'], len(order)))

    def _rules(self, cmds, rules):
        for r in rules:
            for cmd in cmds:
                if 'apply' in r:
                    self._apply(*r['apply'], cmd, r['text'])
                else:
                    into = self.undone if r['kind'] == 'undone' else self.rules
                    into.append(dict(r, cmd=cmd, rank=NEW_RANK.get(r['rank'], r['rank'])))

    def _statements(self, sec, found):
        out = []
        for x in found:
            x = dict(x, rank=NEW_RANK.get(x['rank'], x['rank']), about=None)
            m = re.match(r'(.*)\s+about (.*)$', x['text']) if sec == 'axioms' else None        # the last "about" of the sentence
            if m and all(re.match(r'\w+\.?$', a.strip()) for a in m.group(2).split(',')):
                x.update(text=m.group(1), about=[a.strip().rstrip('.') for a in m.group(2).split(',')])
            elif m and (',' in m.group(2) or re.search(r'\b[A-Z]\w*\.?$', m.group(2))):
                self.f('error', 'W2', f'{x["id"]}: after "about" come names of terms or settings, with commas: '
                                      f'"about {m.group(2)[:40]}" (or it is part of the sentence: then end it otherwise)')
            out.append(x)
        return out

    def _known(self, name, typ):
        """which template `known x` stands for: `Exists(X)` when the input is called after its kind (`known dock`, a
        Dock that must be there), else `Exists(x)` (`known to optional Part`: checked only when it is given)"""
        T = next((t for t in self.records if t.lower() == name), None)
        return T if T and typ in (None, T) else name

    def _apply(self, name, arg, cmd, full):
        kind = 'input' if arg[0].islower() else 'Thing'
        t = TEMPLATES.get((name, kind))
        if t is None:
            self.f('error', 'S2', f'no template {name}({kind}) in kernel/templates.fll: {full[:80]}')
            return
        fill = lambda x: x.replace('{thing}', arg.lower()).replace('{input}', arg)
        text = f'apply {name}({arg}) on {cmd}'
        self.rules.append({'id': f'{name}({arg})@{cmd}', 'tmpl': name + ('Input' if kind == 'input' else ''),
                           'arg': arg, 'T': None if kind == 'input' else arg, 'cmd': cmd, 'rank': t['rank'],
                           'kind': 'reject', 'reason': fill(t['reason']), 'cond': fill(t['cond']),
                           'unless': None, 'text': f'{text}  # {fill(t["reason"])} when {fill(t["cond"])}'})


def whole(text, path=None):
    """the spec, for a tool that proves nothing itself: a file with a mistake against the grammar is refused, never read in part"""
    s = Spec(text, path)
    wrong = [m for _, code, m in s.findings if code == 'SY']
    if wrong:
        raise SpecError(wrong[0])
    return s


def keep_order(doc):
    """`refusals` of a spec that commands were taken out of: only the reasons that are left"""
    if (sec := doc.section('refusals')) and sec[2]:
        given = Spec(doc.text()).reasons()
        left = [r for r in reader.file(doc.text()).refusals if r in given]
        sec[1] = ''
        sec[2][:] = [{**sec[2][0], 'lines': ['  ' + ', '.join(left), '']}] if left else []
        if not left:
            doc.sections.remove(sec)
