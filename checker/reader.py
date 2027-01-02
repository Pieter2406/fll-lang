#!/usr/bin/env python3
"""What a spec says, read by grammar/fll.grammar. The grammar finds the sentences; this file only puts their parts in a shape that the
checker works with. It looks at no text to find out what something is: new syntax starts as a rule in the grammar, and here
stands what that rule means.

  file(text)            the sections of a spec: words, settings, commands with their rules, and all other statements
  cond, expr, effects   one condition, expression or list of effects, from its text
  type_of(text)         the type of a field

A condition is a tuple, so that two of the same are equal and can be the key of a dict:
  condition    ('or', (all, …))         each `all` is a tuple of tests that must all hold
  test         ('not', test) ('paren', condition) ('q', every|some|no|no two, status, Term, names, condition)
               ('cmp', sign, a, b) ('overlaps', a, b) ('in', a, setting) ('is', a, not?, what) ('truth', a)
  what         ('words', the words, the words after each `or`) ('inside', a, words or None) ('expr', a)
  expression   ('num', 3) ('text', '"a"') ('path', ('stay', 'dock')) ('neg', a) ('sum2', sign, a, b) ('range', a, b) ('call', name, (a, …))
               ('count', status, Term, names, condition) ('sum', a, status, Term, names, condition)
An effect:
  ('emits', name, ((name or None, value), …))  ('create', Term, name, ((field, 'value' | 'word' | 'same', what), …))
  ('becomes', path, value)  ('forevery', Term, name, condition or None, create or becomes)
A value: ('value', condition or None, expression or None, its text). `(a.done)` can be read as both.
"""
import functools, re
import grammar


class SpecError(Exception):
    pass


SIGNS = {'<=': '≤', '>=': '≥', '!=': '≠', '*': '×', '/': '÷'}


def outside_quotes(text, fn):
    """fn on every part of the text that is not between quotes"""
    parts = re.split(r'("[^"]*")', text)
    return ''.join(x if i % 2 else fn(x) for i, x in enumerate(parts))


class Reading:
    """the parts of one text that the grammar has read"""
    def __init__(self, s, names=()):
        self.s, self.names = s, names                   # names of several words, which the grammar joins: Open·item

    def raw(self, a, b):
        t = re.sub(r'\n[§•›]', ' ', self.s[a:b])
        for n in self.names:
            t = t.replace(n.replace(' ', '·'), n)
        return outside_quotes(t, lambda x: re.sub(' +', ' ', x)).strip()

    def text(self, n):
        return self.raw(n.start, n.end)

    def head(self, n):
        """what stands in n before the first rule inside it"""
        return self.s[n.start:n.kids[0].start if n.kids else n.end].strip()

    def plain(self, n):
        """the text, with `s has same dock` written out as `s.dock = dock`"""
        out, a, todo, same = '', n.start, [n], []
        while todo:
            x = todo.pop()
            same += [x] if x.rule == 'HasSame' else []
            todo += x.kids
        for x in sorted(same, key=lambda x: x.start):
            f = self.text(x.kids[1])
            out += self.s[a:x.start] + f'{self.text(x.kids[0])}.{f} = {f}'
            a = x.end
        return Reading(out + self.s[a:n.end], self.names).raw(0, None)

    # ------------------------------------------------------------ conditions
    def cond(self, n):
        return ('or', tuple(tuple(self.test(x) for x in a.kids) for a in n.kids))

    def things(self, n):
        """`docked Stay a, b` as (status, Term, names)"""
        kind = [self.text(k) for k in n.kids[0].kids]
        return (kind[0] if len(kind) > 1 else None, kind[-1], tuple(self.text(k) for k in n.kids[1:]))

    def test(self, n):
        k = n.kids[0]
        if n.rule in ('Not', 'Test') and k.rule in ('Not', 'Quantified', 'Test'):
            return ('not', self.test(k)) if k.rule == 'Not' else self.test(k)
        if n.rule == 'Quantified':
            if k.rule == 'Kind':
                names = [x for x in n.kids if x.rule in ('Kind', 'Name')]
                return ('q', 'no two', *self.things(grammar.Node('Things', k.start, k.end, names)), self.cond(n.kids[-1]))
            return ('q', self.head(n), *self.things(k), self.cond(n.kids[1]))
        if k.rule == 'Bracketed':
            return ('paren', self.cond(k.kids[0]))
        if k.rule == 'HasSame':
            f = self.text(k.kids[1])
            return ('cmp', '=', ('path', (*self.text(k.kids[0]).split('.'), f)), ('path', (f,)))
        if k.rule == 'Truth':
            return ('truth', self.expr(k.kids[0]))
        left, how = self.expr(k.kids[0]), k.kids[1]
        if how.rule == 'Compare':
            sign = self.text(how)
            return ('cmp', SIGNS.get(sign, sign), left, self.expr(k.kids[2]))
        if how.rule == 'Expression':
            return ('overlaps', left, self.expr(how))
        if how.rule == 'Name':
            return ('in', left, self.text(how))
        return ('is', left, 'not' in self.s[k.kids[0].end:how.start].split(), self.what(how))

    def what(self, n):
        text = self.text(n)
        words = tuple(text.split()) if re.fullmatch(r'\w+( \w+)*', text) else None
        k = n.kids[0] if n.kids else None
        if k and k.rule == 'OneOf':
            one = tuple(self.text(w) for w in k.kids)
            return ('words', one[:1], one[1:])
        if k and k.rule == 'Expression' and k.start > n.start:
            return ('inside', self.expr(k), words)
        if words and (len(words) == 1 and not words[0].isdigit() or k and k.rule == 'Phrase'):
            return ('words', words, ())
        return ('expr', self.expr(k))

    # ------------------------------------------------------------ expressions
    def expr(self, n):
        k = n.kids
        if n.rule in ('Expression', 'Sum', 'Product'):
            a = self.expr(k[0])
            if n.rule == 'Expression':
                return ('range', a, self.expr(k[1])) if len(k) > 1 else a
            for sign, b in zip(k[1::2], k[2::2]):
                sign = self.text(sign)
                a = ('sum2', SIGNS.get(sign, sign), a, self.expr(b))
            return a
        if n.rule == 'Unary':
            return ('neg', self.expr(k[0])) if k[0].rule == 'Unary' else self.expr(k[0])
        if n.rule == 'Primary':
            return self.expr(k[0])
        if n.rule == 'Number':
            return ('num', int(self.text(n)))
        if n.rule == 'Quoted':
            return ('text', self.text(n))
        if n.rule == 'Path':
            return ('path', tuple(self.text(n).split('.')))
        if n.rule == 'Call':
            return ('call', self.text(k[0]), tuple(self.expr(x) for x in k[1:]))
        if n.rule == 'CountOf':
            return ('count', *self.things(k[0]), self.cond(k[1]))
        return ('sum', self.expr(k[0]), *self.things(k[1]), self.cond(k[2]))

    # ------------------------------------------------------------ effects
    def value(self, n):
        k = n.kids[0] if n.rule == 'Value' else n
        if k.rule == 'Expression':
            return ('value', None, self.expr(k), self.plain(n))
        c = self.cond(k.kids[0] if k.rule == 'Bracketed' else k)
        return ('value', c, single(c), self.plain(n))

    def effect(self, n):
        k = n.kids
        if n.rule == 'Effect':
            return self.effect(k[0])
        if n.rule == 'Emits':
            return ('emits', self.text(k[0]), tuple((self.text(a.kids[0]) if len(a.kids) > 1 else None, self.value(a.kids[-1])) for a in k[1:]))
        if n.rule == 'Create':
            given = []
            for g in k[2:]:
                f, v = self.text(g.kids[0]), g.kids[1] if len(g.kids) > 1 else None
                given.append((f, 'same', None) if v is None else (f, 'word', self.text(v)) if v.rule == 'Word' else (f, 'value', self.value(v)))
            return ('create', self.text(k[0]), self.text(k[1]), tuple(given))
        if n.rule == 'Becomes':
            return ('becomes', tuple(self.text(k[0]).split('.')), self.value(k[1]))
        return ('forevery', self.text(k[0]), self.text(k[1]), self.cond(k[2]) if k[2].rule == 'Condition' else None, self.effect(k[-1]))

    def effects(self, n):
        """(the condition behind `when` or None, the effects)"""
        when = self.cond(n.kids[0]) if n.kids[0].rule == 'Condition' else None
        return when, tuple(self.effect(k) for k in n.kids if k.rule == 'Effect')

    def body(self, n):
        """effects as other tools read them: `T x exists with …`, `x.f = v`"""
        def one(e):
            k = e.kids
            if e.rule == 'Effect':
                return one(k[0])
            if e.rule == 'Create':
                return f'{self.text(k[0])} {self.text(k[1])} exists with ' + self.plain(grammar.Node('', k[2].start, e.end, k[2:]))
            if e.rule == 'Becomes':
                return f'{self.text(k[0])} = {self.plain(k[1])}'
            if e.rule == 'ForEvery':
                return self.plain(grammar.Node('', e.start, k[-1].start, k[:-1])) + ' ' + one(k[-1])
            return self.plain(e)
        when = f'when {self.plain(n.kids[0])}, ' if n.kids[0].rule == 'Condition' else ''
        return when + '; '.join(one(k) for k in n.kids if k.rule == 'Effect')

    # ------------------------------------------------------------ the sections of a spec
    def type(self, n):
        k = n.kids[0]
        end = self.s[k.end:n.end].split()
        t = {'opt': k.start > n.start}
        if k.rule == 'Choices':
            t.update(k='enum', vals=[self.text(w) for w in k.kids])
        elif k.rule == 'Plain':
            word = self.text(k)
            t.update(k=SCALAR[word], nonneg=word in NONNEG, word=word)
        else:
            t.update(k='ref', T=self.text(k))
        return dict(t, **{w: True for w in end})

    def rule(self, n):
        """a rule under a command, or `apply …` as {'apply': (template, word)}"""
        n = n.kids[0]
        text, k = self.text(n), n.kids
        if n.rule == 'Apply':
            return {'text': text, 'apply': tuple(self.text(k[0])[:-1].split('('))}
        rid, _, rank = self.text(k[-1])[1:-1].partition(' ')
        r = {'id': rid, 'rank': rank or 'functional', 'text': text, 'form': n.rule.lower()}
        if n.rule == 'Then':
            return dict(r, kind='does', then=self.text(k[0]), body=self.body(k[0]))
        if n.rule == 'Undone':
            return dict(r, kind='undone', **self.undone(k[:-1]))
        conds, unless = [x for x in k if x.rule == 'Condition'], [self.text(x) for x in k if x.rule == 'Id']
        r.update(kind='reject', reason=self.text(k[-2]), unless=unless[0] if unless else None)
        if n.rule == 'Refuses':
            return dict(r, cond=self.plain(conds[0]))
        need = self.plain(conds[0])
        r.update(need=self.text(conds[0]), cond=f'not ({need})')
        if len(conds) > 1:
            r.update({'if': self.text(conds[1]), 'cond': f'({self.plain(conds[1])}) and not ({need})'})
        return r

    def undone(self, k):
        """`undone when …, by put_back(shelf, name = shelf.name) within 60 minutes, leaving …`: the condition, the other command, what
        it is sent {input: None (the input called so) | ('new', Term) | a value}, (a number or a setting, in minutes each) and
        what may stay otherwise [('field', Term, field) | ('thing', status, Term, name or None, condition or None)]"""
        of, out = lambda rule: [x for x in k if x.rule == rule], {'when': None, 'within': None, 'sent': [], 'leaving': []}
        for x in of('Condition'):
            out['when'] = self.cond(x)
        for x in of('Sent'):
            what = x.kids[1] if len(x.kids) > 1 else None
            out['sent'].append((self.text(x.kids[0]), what and (('new', self.text(what.kids[0])) if what.rule == 'NewThing' else self.value(what))))
        for x in of('Within'):
            n, unit = self.text(x.kids[0]), self.s[x.kids[0].end:x.end].strip()
            out['within'] = int(n) if n.isdigit() else n, {'d': 1440, 'h': 60, 'm': 1}[unit[0]]
        for x in of('Left'):
            if x.kids[0].rule == 'Kind':
                kind = [self.text(w) for w in x.kids[0].kids]
                named = (self.text(x.kids[1]), self.cond(x.kids[2])) if len(x.kids) > 1 else (None, None)
                out['leaving'].append(('thing', kind[0] if len(kind) > 1 else None, kind[-1], *named))
            else:
                out['leaving'].append(('field', *[self.text(w) for w in x.kids]))
        return dict(out, by=self.text(of('Opens')[0]))

    def input(self, n):
        """(None | 'new' | 'known', its name, its type or None, the thing that is new, what is done to a text that is sent:
        {} or {'trimmed': True, 'cut': 80} with one of the two or both)"""
        k = list(n.kids)
        thing = self.text(k.pop(0)) if k[0].rule == 'Term' else None
        mark = 'new' if thing else 'known' if k[0].start > n.start else None
        shape = {}
        if k[-1].rule == 'Shape':
            s = k.pop()
            shape = {**({'trimmed': True} if self.text(s).startswith('trimmed') else {}), **({'cut': int(self.text(s.kids[0]))} if s.kids else {})}
        return mark, self.text(k[0]), self.text(k[1]) if len(k) > 1 else None, thing, shape

    def command(self, n):
        """(name, inputs, roles, rules); for rules that commands share: ([names], None, None, rules)"""
        rules = [self.rule(k) for k in n.kids if k.rule == 'Rule']
        if n.rule == 'Shared':
            return [self.text(k) for k in n.kids if k.rule == 'Name'], None, None, rules
        head = n.kids[0].kids
        return (self.text(head[0]), [self.input(i) for k in head if k.rule == 'Inputs' for i in k.kids],
                [self.text(k) for k in head if k.rule == 'Term'], rules)

    def entry(self, n):
        """a word of the glossary: its definition, its fields, and the lines that say what a word or function means"""
        name, *role, says = [k for k in n.kids if k.rule != 'EntryLine']
        e = {'name': self.text(name), 'person': bool(role), 'def': self.text(says), 'fields': [], 'says': [], 'from': None}
        for line in [k for k in n.kids if k.rule == 'EntryLine']:
            k = line.kids[0]
            if k.rule == 'Fields':
                e['fields'] += [(self.text(f.kids[0]), self.type(f.kids[1]), self.text(f)) for f in k.kids if f.rule == 'Field']
            elif k.rule == 'Origin':
                e['from'] = self.text(k.kids[0])
            else:
                e['says'].append(self.meaning(k))
        return e

    def meaning(self, k):
        if k.rule == 'Meaning':
            name, phrase, body = k.kids
            return {'text': self.text(k), 'word': self.text(phrase), 'param': self.text(name), 'body': self.plain(body)}
        ps = [tuple(self.text(x) for x in p.kids) for p in k.kids if p.rule == 'Parameter']
        end = k.kids[-1]
        how = self.s[max([k.kids[0].end] + [x.end for x in k.kids[:-1]]):end.start].split()[-1]
        return {'text': self.text(k), 'function': self.text(k.kids[0]), 'params': ps, 'how': how, 'body': self.plain(end)}

    def statement(self, n):
        """an invariant, promise, axiom or obligation"""
        i, rank = n.kids[:2]
        out = {'id': self.text(i), 'rank': self.text(rank), 'text': self.raw(rank.end, n.end)}
        if n.rule == 'Invariant':
            out['text'] = self.plain(n.kids[2])
        if n.rule == 'Obligation':
            out.update(kind=self.s[rank.end:n.kids[2].start].split(':')[0].strip(), text=self.text(n.kids[2]))
        return out

    def query(self, n):
        """(name, [(input, its type or None)], the sentence behind `gives` or None, the axiom behind `is described by`)"""
        k, inputs = n.kids, []
        if k[1].rule == 'QueryInputs' if len(k) > 1 else False:
            for x in k[1].kids:
                if x.rule == 'Name':
                    inputs.append((self.text(x), None))
                else:
                    inputs[-1] = (inputs[-1][0], self.text(x))
        ids = [self.text(x) for x in k if x.rule == 'Id']
        return self.text(k[0]), inputs, None if ids else self.text(k[-1]), ids[0] if ids else None

    # ------------------------------------------------------------ a story
    def change(self, n):
        """one line of a story: {'do': add | remove | set | retire | depends | toggle, …}. `what` says which part it is about; `node` is
        the statement that is added, for who wants it as it is written."""
        n, k = n.kids[0], n.kids[0].kids
        do = n.rule.lower()
        if do == 'depends':
            return {'do': do, 'on': [self.text(x) for x in k]}
        if do in ('toggle', 'retire'):
            return {'do': do, 'target': self.raw(k[0].start, n.end)}
        if do == 'set' and k[0].rule == 'Order':
            return {'do': do, 'target': 'refusals', 'field': 'order', 'new': self.text(k[0]), 'old': self.text(k[-1])}
        if do == 'set':
            m = re.compile(r'( *\. *\w+)? +to *').match(self.s, k[0].end)        # `R1.requires to "…"`, `setting.max to 3`
            name, new = self.text(k[0]), re.sub(r'\s*,\s*was$', '', self.raw(m.end(), k[-1].start))
            return {'do': do, 'target': name if m.group(1) else 'settings', 'field': m.group(1).strip(' .') if m.group(1) else name,
                    'new': new, 'old': self.text(k[-1])}
        words = self.s[n.start:k[0].start].replace(':', '').split()
        last = k[-1]
        if last.rule == 'WhenPart':
            return {'do': do, 'what': 'when', 'target': self.text(last.kids[0]), 'value': self.text(last.kids[1])}
        if last.rule == 'Place':                            # `add to refusals: too_late before closed`
            return {'do': do, 'what': 'refusal', 'target': 'refusals', 'field': self.text(last.kids[0]), 'value': ' '.join(self.text(last).split())}
        what = words[1]
        if what == 'use':                                   # a word of another context, or the context itself
            ctx, word = self.text(k[0]), self.text(k[1]) if len(k) > 1 else ''
            return {'do': do, 'what': what, 'target': 'uses', 'field': f'{word} of {ctx}' if word else ctx, 'value': word}
        if what == 'published' and words[2:3] == ['field']:  # one more field of a word that is given already
            return {'do': do, 'what': 'published field', 'target': 'publishes', 'field': f'{self.text(k[0])}.{self.text(k[1])}',
                    'value': self.text(k[1])}
        if what == 'published':                             # a word given to other contexts, with the fields they may read
            return {'do': do, 'what': what, 'target': 'publishes', 'field': self.text(last.kids[0]),
                    'value': ', '.join(self.text(f) for f in last.kids[1:])}
        if what == 'rule':
            return {'do': do, 'what': what, 'to': [self.text(x) for x in k[:-1]], 'node': last}
        if what == 'setting':
            return {'do': do, 'what': what, 'target': 'settings', 'field': self.text(last if last.rule == 'Relation' else last.kids[0]),
                    'value': self.text(last)}
        if what in ('field', 'value', 'meaning'):
            field = self.text(last.kids[0]) if what == 'field' else self.text(k[1]) if what == 'value' else None
            if what == 'meaning':
                m = self.meaning(last)
                field = m['function'] + '()' if 'function' in m else 'is ' + m['word'].lower()
            return {'do': do, 'what': what, 'target': self.text(k[0]), 'field': field, 'value': self.text(last)}
        return {'do': do, 'what': what, 'node': last}

    def template(self, n):
        name, param, rank, cond = n.kids
        return self.text(name), self.text(param), {'rank': self.text(rank), 'reason': self.raw(rank.end, cond.start).split()[1], 'cond': self.text(cond)}


SCALAR = {'count': 'int', 'number': 'int', 'money': 'int', 'percent': 'int', 'date': 'int', 'moment': 'int',
          'yes/no': 'bool', 'text': 'text', 'period': 'period'}
NONNEG = {'count', 'percent', 'date', 'moment', 'period'}   # whole numbers >= 0 by type


def single(c):
    """the expression, when a condition is nothing but a name or a call (also between brackets); else None"""
    if len(c[1]) == 1 and len(c[1][0]) == 1:
        t = c[1][0][0]
        return t[1] if t[0] == 'truth' else single(t[1]) if t[0] == 'paren' else None
    return None


# ---------------------------------------------------------------- one sentence
def sentence(text, *rules):
    """the text as the first of these rules that reads it: (Reading, Node)"""
    text = ' '.join(text.split('\n'))
    first = None
    for rule in rules:
        node, err = grammar.the().read(text, rule)
        if node:
            return Reading(text), node
        first = first if first and first[0] >= err[0] else err
    p, exp = first
    raise SpecError(f'{grammar.message(text[p:].strip(), exp)}, in: {text.strip()}')


def _one(read, *rules):
    @functools.lru_cache(None)
    def of(text):
        r, n = sentence(text, *rules)
        return getattr(r, read)(n)
    return of


cond, effects = _one('cond', 'Condition'), _one('effects', 'Effects')
value = _one('value', 'Condition', 'Expression')
query = _one('query', 'Query')


def type_of(text):
    r, n = sentence(text, 'Type')
    return r.type(n)


# ---------------------------------------------------------------- a whole spec
class File:
    """a spec, section by section. `wrong` holds the mistakes [(line, column, message)]; what they stand in is left out."""
    def __init__(self, text, names=()):
        tree, s, self.wrong = grammar.parse(text, names)
        self.readable = tree is not None
        self.sections = []                              # their names, in order
        self.context, self.uses, self.publishes, self.entries, self.settings, self.relations = None, [], {}, [], [], []
        self.commands, self.queries, self.templates, self.refusals = [], [], [], []
        self.statements = {'invariants': [], 'promises': [], 'axioms': [], 'obligations': []}
        r = Reading(s, sorted(set(names) | set(grammar.several(text)), key=len, reverse=True))
        for n in tree.kids if tree else ():
            if n.rule == 'Context':
                self.sections.append('context')
                self.context = r.text(n.kids[0])
                continue
            n = n.kids[0]
            sec = n.rule.lower()
            self.sections.append(sec)
            kids = [k for k in n.kids if k.rule not in ('Comma', 'NextField')]
            if sec == 'uses':
                for line in kids:
                    names = [r.text(k) for k in line.kids if k.rule == 'ContextName']
                    words = [r.text(k) for k in line.kids if k.rule == 'Term']
                    self.uses += [(names[0], words)] if words else [(u, []) for u in names]
            elif sec == 'publishes':
                self.publishes.update({r.text(p.kids[0]): [r.text(f) for f in p.kids[1:]] for p in kids})
            elif sec == 'glossary':
                self.entries += [r.entry(k) for k in kids]
            elif sec == 'settings':
                said = [x for line in kids for x in line.kids]
                self.settings += [(r.text(x.kids[0]), r.text(x.kids[1])) for x in said if x.rule == 'Setting']
                self.relations += [r.plain(x.kids[0]) for x in said if x.rule == 'Relation']
            elif sec == 'refusals':
                self.refusals += [r.text(x) for k in kids for x in k.kids if x.rule == 'Id']
            elif sec == 'commands':
                self.commands += [r.command(k) for k in kids]
            elif sec in self.statements:
                self.statements[sec] += [r.statement(k) for k in kids]
            elif sec == 'queries':
                self.queries += [r.text(k) for k in kids]
            else:
                self.templates += [r.template(k) for k in kids]


class Story:
    """a story: its id, title and base, and its changes, each with the lines it is written on (`lines`, and `at`: where on the first
    of them the statement starts that is added)"""
    def __init__(self, text, names=()):
        tree, s, self.wrong = grammar.parse(text, names)
        if self.wrong:
            return
        at = grammar.layout(text, names)[1]
        r = Reading(s, sorted(set(names) | set(grammar.several(text)), key=len, reverse=True))
        head = [k for k in tree.kids if k.rule != 'Change']
        self.id = r.text(head[0])
        self.title = r.text(head[1])[1:-1] if len(head) > 1 else None
        first = next((k.start for k in tree.kids if k.rule == 'Change'), len(s))
        base = re.search(r'\bbased on (\w+)', s[head[-1].end:first])
        self.base = base.group(1) if base else None
        raw = text.split('\n')
        starts = [at[k.start][0] for k in tree.kids if k.rule == 'Change'] + [len(raw)]
        self.changes = []
        for k, a, b in zip([k for k in tree.kids if k.rule == 'Change'], starts, starts[1:]):
            c = r.change(k)
            if 'node' in c:                                 # what is added may start on the line below `add rule to put:`
                a, c['at'] = at[c.pop('node').start]
            c['lines'] = [l for l in raw[a:b] if grammar.uncomment(l).strip()]
            self.changes.append(c)


@functools.lru_cache(64)
def file(text, names=()):
    return File(text, names)
