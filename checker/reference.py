#!/usr/bin/env python3
"""A second reading of FLL, written from the description of the language and not from fllc's proofs: it works out, by plain calculation
on one concrete situation, which reject rules of a command apply. test_reference.py compares it with what fllc's
formulas say for the same situation. Where the two differ, one of them reads the language wrongly.

It shares with fllc only the reading of the file's structure (sections, glossary, rule lines) and the splitting into words.
A situation is the `situation` of an example (see examples.py): every thing, field, input and list is given.
"""
import copy, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fllc import split_top, split_when, tokenize

CMP = ('=', '≠', '<', '≤', '>', '≥')


class Skip(Exception):
    """outside what a situation pins down (a text between quotes, a division by zero)"""


class Full(Skip):
    """the situation has no place left for a new thing: the same one with more room can be calculated"""


class Wrong(Exception):
    pass


def ty(k, T=None, vals=None):
    return {'k': k, 'T': T, 'vals': vals}


INT, BOOL = ty('int'), ty('bool')


class Reading:
    def __init__(self, spec, P, input_types):
        self.s, self.P = spec, P
        self.inputs = {n: ft for n, (ft, _) in input_types.items()}

    # ---- the situation
    def decode(self, v, t):
        if t['k'] == 'enum':
            return v['enum']
        if isinstance(v, dict):
            return v['i']
        return v

    def sort_of(self, T):
        return 'Person' if T == 'Person' or self.s.terms[T]['person'] else T

    def exists(self, T, i):
        recs = self.P['state'].get(T)
        return bool(recs) and i is not None and i < len(recs) and recs[i]['exists']

    def field(self, T, i, f):
        ft = self.s.records[T]['fields'][f]
        t = ty(ft['k'], ft.get('T'), ft.get('vals'))
        if i is None:                                      # a field of nothing is empty
            return t, None
        rec = self.P['state'][T][i]
        if ft.get('opt') and not rec.get(f + '?'):          # also a field the example predates
            return t, None
        if ft['k'] == 'period':
            return t, (rec[f + '.start'], rec[f + '.end'])
        return t, self.decode(rec[f], t)

    def inside(self, T, a, b):
        f = self.s.trees[T]
        seen = set()
        while a is not None and a not in seen and self.exists(T, a):
            seen.add(a)
            a = self.field(T, a, f)[1]
            if a is not None and a == b and self.exists(T, b):
                return True
        return False

    # ---- words
    def run(self, text, env, want):
        self.t, self.i, self.env = tokenize(text), 0, dict(env)
        v = self.cond() if want == 'cond' else self.term()
        if self.i != len(self.t):
            raise Wrong(f'left over: {self.t[self.i:]}')
        return v

    def sub(self, text, env, want):
        saved = self.t, self.i, self.env
        try:
            return self.run(text, env, want)
        finally:
            self.t, self.i, self.env = saved

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else None

    def take(self, want=None):
        t = self.peek()
        if t is None or (want is not None and t != want):
            raise Wrong(f'expected {want}, found {t}')
        self.i += 1
        return t

    # ---- conditions: or, and, not, quantifiers
    def cond(self):
        a = self.conj()
        while self.peek() == 'or':
            self.take(); b = self.past(self.conj) if a and self.P.get('lazy') else self.conj(); a = a or b
        return a

    def conj(self):
        a = self.neg()
        while self.peek() == 'and':
            self.take(); b = self.past(self.neg) if not a and self.P.get('lazy') else self.neg(); a = a and b
        return a

    def past(self, part):
        """reads a part whose value cannot matter any more (`no and …`, `yes or …`): a function of an empty value in it is no reason
        to give up. Only with P['lazy']: the tests of a story do not try such a world at all."""
        self.skipping = getattr(self, 'skipping', 0) + 1
        try:
            return part()
        finally:
            self.skipping -= 1

    def neg(self):
        if self.peek() == 'not':
            self.take(); return not self.neg()
        if self.peek() in ('some', 'no', 'every'):
            return self.quant()
        return self.atom()

    def binder(self):
        status = None
        if self.peek()[0].islower() and self.peek(1)[0].isupper():
            status = self.take()
        T = self.take()
        names = [self.take()]
        while self.peek() == ',':
            self.take(); names.append(self.take())
        self.take(':')
        return status, T, names

    def of_kind(self, status, T, i):
        """the things a binder ranges over: those that exist, with the status or adjective when one is named"""
        if not self.exists(T, i):
            return False
        if not status:
            return True
        for f, ft in self.s.records[T]['fields'].items():
            if ft['k'] == 'enum' and status in ft['vals']:
                return self.field(T, i, f)[1] == status
        for param, phrase, body, _ in self.s.preds:
            if phrase == [status.lower()]:
                return self.sub(body, {param: (ty('ref', T), i)}, 'cond')
        raise Wrong(f'{status} {T}')

    def each(self, T, names, status, body_at):
        """every way to give the names a thing of kind T; yields the body's value for each"""
        there = [i for i in range(len(self.P['state'].get(T, []))) if self.exists(T, i)]
        saved, end = dict(self.env), None

        def go(k, picked):
            nonlocal end
            if k == len(names):
                if all(self.of_kind(status, T, i) for i in picked):
                    self.i = body_at
                    v = self.cond()
                    end = self.i
                    yield picked, v
                return
            for i in there:
                self.env[names[k]] = (ty('ref', T), i)
                yield from go(k + 1, picked + [i])
        out = list(go(0, []))
        if end is None:                                    # nothing of that kind: still read past the body
            for nm in names:
                self.env[nm] = (ty('ref', T), None)
            self.i = body_at
            self.skipping = getattr(self, 'skipping', 0) + 1
            try:
                self.cond()
            except Skip:
                pass
            finally:
                self.skipping -= 1
            end = self.i
        self.env, self.i = saved, end
        return out

    def quant(self):
        q = self.take()
        two = q == 'no' and self.peek() == 'two'
        if two:
            self.take()
        status, T, names = self.binder()
        vals = self.each(T, names, status, self.i)
        if two:
            return not any(v for picked, v in vals if picked[0] != picked[1])
        if q == 'some':
            return any(v for _, v in vals)
        if q == 'no':
            return not any(v for _, v in vals)
        return all(v for _, v in vals)

    # ---- tests on values
    def atom(self):
        if self.peek() == '(':
            save = self.i
            try:
                self.take('('); c = self.cond(); self.take(')')
                if self.peek() not in CMP and self.peek() not in ('+', '-', '×', '÷', 'mod'):
                    return c
            except Wrong:
                pass
            self.i = save
        t, a = self.term()
        op = self.peek()
        if op in CMP:
            self.take(); u, b = self.term()
            return self.compare(t, a, op, u, b)
        if op == 'overlaps':
            self.take(); u, b = self.term()
            if a is None or b is None:
                return False
            if t['k'] == 'range':
                return a[0] <= b[1] and b[0] <= a[1]
            return a[0] < b[1] and b[0] < a[1]
        if op == 'in':
            self.take(); n = self.take()
            return a is not None and self.P['lists'][n][a]
        if op == 'is':
            self.take()
            if self.peek() == 'not':
                self.take(); return not self.is_rest(t, a)
            return self.is_rest(t, a)
        if t['k'] == 'bool':
            return a is True
        raise Wrong(f'no test after {self.t[:self.i]}')

    def compare(self, t, a, op, u, b):
        if op == '≠':
            return not self.compare(t, a, '=', u, b)
        if a is None or b is None:                         # an empty value equals nothing and is not before or after
            return False
        if op == '=':
            return a == b
        return {'<': a < b, '≤': a <= b, '>': a > b, '≥': a >= b}[op]

    def is_rest(self, t, a):
        best = None
        for param, phrase, body, _ in self.s.preds:
            n = len(phrase)
            if [x.lower() for x in self.t[self.i:self.i + n]] == phrase and (best is None or n > len(best[1])):
                best = (param, phrase, body)
        if best:
            self.i += len(best[1])
            return self.sub(best[2], {best[0]: (t, a)}, 'cond')
        w = self.peek()
        if t['k'] == 'enum' and w in t['vals']:
            opts = [self.take()]
            while self.peek() == 'or' and self.peek(1) in t['vals'] and self.peek(2) not in ('.', 'is', '=', '≠', '..'):
                self.take(); opts.append(self.take())
            return a is not None and a in opts
        if w == 'none':
            self.take(); return a is None
        if w == 'given':
            self.take(); return a is not None
        if w == 'known' and t['k'] == 'ref':
            self.take()                                    # a Person is always known, when there is one
            return a is not None and (t['T'] not in self.s.records or self.exists(t['T'], a))
        if w == 'empty' and t['k'] == 'text':
            self.take()
            return a is None or self.table('empty', [{'el': 'Text', 'i': a}])
        if w == 'inside' and t['k'] == 'ref':
            self.take(); u, b = self.term()
            return a is not None and b is not None and self.inside(t['T'], a, b)
        if w in ('a', 'an') and self.peek(1) in self.s.records and self.s.records[self.peek(1)]['person']:
            self.take(); T = self.take()
            return a is not None and self.exists(T, a)
        u, b = self.term()
        return self.compare(t, a, '=', u, b)

    def table(self, name, args):
        fi = self.P['opaque'].get(name)
        if fi is None:
            raise Skip(name)
        for k, v in fi['entries']:
            if k == args:
                return v
        return fi['else']

    # ---- values
    def term(self):
        t, a = self.plus()
        if self.peek() == '..':
            self.take(); _, b = self.plus()
            return ty('range'), (None if a is None or b is None else (a, b))
        return t, a

    def plus(self):
        t, a = self.times()
        while self.peek() in ('+', '-'):
            op = self.take(); _, b = self.times()
            a = None if a is None or b is None else (a + b if op == '+' else a - b)
        return t, a

    def times(self):
        t, a = self.unary()
        while self.peek() in ('×', '÷', 'mod'):
            op = self.take(); _, b = self.unary()
            if a is None or b is None:
                a = None
            elif op == '×':
                a = a * b
            elif b <= 0:
                if not getattr(self, 'skipping', 0):
                    raise Skip('÷ or mod by a number that is not above 0')
                a = 0
            else:
                a = a // b if op == '÷' else a % b
        return t, a

    def unary(self):
        if self.peek() == '-':
            self.take(); t, a = self.unary()
            return t, (None if a is None else -a)
        return self.primary()

    def over(self):
        """(binder: condition) -> the things it holds, and where the text goes on"""
        self.take('(')
        status, T, names = self.binder()
        vals = self.each(T, names[:1], status, self.i)
        self.take(')')
        return T, names[0], [p[0] for p, v in vals if v]

    def primary(self):
        w = self.peek()
        if w is None:
            raise Wrong('ends too early')
        if w.isdigit():
            self.take(); return INT, int(w)
        if w in ('yes', 'no') and w not in self.env and w not in self.inputs:
            self.take(); return BOOL, w == 'yes'
        if w == '(':
            self.take(); v = self.term(); self.take(')'); return v
        if w.startswith('"'):
            texts = self.P.get('texts')                    # the texts of the situation by their words, when it has them (loop/cases.py)
            if texts is None:
                raise Skip('a text between quotes')
            self.take(); return ty('text'), texts.setdefault(w[1:-1], len(texts))
        if w == 'count' and self.peek(1) == 'of':
            self.take(); self.take()
            return INT, len(self.over()[2])
        if w == 'sum' and self.peek(1) == 'of':
            self.take(); self.take()
            at, depth = self.i, 0
            while not (self.peek() == 'over' and depth == 0):
                depth += {'(': 1, ')': -1}.get(self.take(), 0)
            self.take('over')
            T, name, things = self.over()
            end, saved, total = self.i, dict(self.env), 0
            for i in things:
                self.env[name] = (ty('ref', T), i)
                self.i = at
                total += self.term()[1] or 0               # an empty value adds nothing
            self.env, self.i = saved, end
            return INT, total
        if w in ('min', 'max') and self.peek(1) == '(':
            self.take(); self.take('(')
            vals = [self.term()[1]]
            while self.peek() == ',':
                self.take(); vals.append(self.term()[1])
            self.take(')')
            return INT, (None if None in vals else (min if w == 'min' else max)(vals))
        if w in self.s.funcs and self.peek(1) == '(':
            d = self.s.funcs[w]
            self.take(); self.take('(')
            args = []
            while self.peek() != ')':
                args.append(self.term())
                if self.peek() == ',':
                    self.take()
            self.take(')')
            if d['how'] == 'means':
                env = {p[0]: a for p, a in zip(d['params'], args)}
                try:
                    return self.sub(d['body'], env, 'term')
                except Wrong:
                    return BOOL, self.sub(d['body'], env, 'cond')
            ret = self.s._ftype(d['body'].split()[:1], w)
            if self.P.get('lazy') and getattr(self, 'skipping', 0):
                return ty(ret['k'], ret.get('T'), ret.get('vals')), None
            sorts = [self.s._ftype([p[1]], w) for p in d['params']]
            enc = [a if so['k'] in ('int', 'bool') else {'el': 'Text' if so['k'] == 'text' else self.sort_of(so['T']), 'i': a}
                   for (_, a), so in zip(args, sorts)]
            if any(a is None for _, a in args):
                raise Skip('a function of an empty value')
            t = ty(ret['k'], ret.get('T'), ret.get('vals'))
            return t, self.decode(self.table(w, enc), t)
        if w in ('date', 'minute', 'weekday') and self.peek(1) == '(':
            self.take(); self.take('('); _, a = self.term(); self.take(')')
            if a is None:
                return INT, None
            return INT, {'date': a // 1440, 'minute': a % 1440, 'weekday': (a // 1440 + 3) % 7}[w]
        return self.path()

    def path(self):
        n = self.take()
        if n in self.env:
            t, a = self.env[n]
        elif n in self.inputs:
            ft = self.inputs[n]
            t = ty(ft['k'], ft.get('T'), ft.get('vals'))
            if ft.get('opt') and not self.P['inputs'].get(n + '?'):    # not given, or an input the example predates
                a = None
            else:
                raw = self.P['inputs'][n]
                a = tuple(raw) if ft['k'] == 'period' else self.decode(raw, t)
        elif n == 'actor':
            t, a = ty('ref', 'Person'), self.P['actor']['i']
        elif n == 'now':
            t, a = INT, self.P['now']
        elif n == 'today':
            t, a = INT, self.P['now'] // 1440
        elif n in self.s.settings:
            t, a = INT, self.P.get('settings', {}).get(n, self.s.settings[n]['default'])
        else:
            raise Wrong(f'unknown word {n}')
        while self.peek() == '.':
            self.take(); f = self.take()
            if t['k'] == 'period' and f in ('start', 'end'):
                t, a = INT, (None if a is None else a[0 if f == 'start' else 1])
            elif t['k'] == 'ref' and t['T'] in self.s.records:
                t, a = self.field(t['T'], a, f)
            else:
                raise Wrong(f'.{f}')
        return t, a


def reasons(spec, input_types, P):
    """the reasons the command of situation P is rejected with, by plain calculation"""
    cmd, r = P['cmd'], Reading(spec, P, input_types)
    rules = [x for x in spec.rules if x['cmd'] == cmd and x['kind'] == 'reject']
    out = set()
    for x in rules:
        hit = r.run(x['cond'], {}, 'cond')
        if hit and x.get('unless'):                      # not where that rule applies (a `does` rule: where its `when` holds)
            u = next(y for y in spec.rules if y['cmd'] == cmd and y['id'] == x['unless'])
            when = u['cond'] if u['kind'] == 'reject' else (split_when(u['body']) or ['yes = yes'])[0]
            hit = not r.run(when, {}, 'cond')
        if hit:
            out.add(x['reason'])
    roles = spec.commands[cmd]['roles']
    if roles:
        def is_a(role):
            for words in (('an ' if role[0] in 'AEIOU' else 'a ') + role, role):
                try:
                    return r.run('actor is ' + words, {}, 'cond')
                except Wrong:
                    continue
            raise Wrong(role)
        if not any(is_a(role) for role in roles):
            out.add('forbidden')
    return sorted(out)


def after(spec, input_types, P):
    """the state after the accepted command of situation P, by plain calculation: {kind: [things]} like P['state'].
    Every value is read in the state before; what no rule sets stays as it was."""
    return worked_out(spec, input_types, P).post


def worked_out(spec, input_types, P):
    """the same, with what it does not tell: `post` and `unset`"""
    a = After(spec, input_types, P)
    for x in spec.rules:
        if x['cmd'] == P['cmd'] and x['kind'] == 'does':
            a.rule(x['body'])
    return a


class After:
    """the state after a command, while its rules are read one by one"""
    def __init__(self, spec, input_types, P):
        self.spec, self.P, self.r, self.post = spec, P, Reading(spec, P, input_types), copy.deepcopy(P['state'])
        self.unset = {}                                        # {(kind, place): the fields of a new thing that no rule has given a value}

    def rule(self, body):
        when = split_when(body)
        if when:
            if not self.r.run(when[0], {}, 'cond'):
                return
            body = when[1]
        for clause in split_top(body, ';'):
            if not clause.startswith('emits'):
                self.clause(clause)

    def clause(self, clause):
        if ' new exists with ' in clause and not self.P.get('first_free'):
            raise Skip('a new thing without a name: which one it is, is free')
        *about, effect = split_top(clause, ':')                # the last one: what the things must be may have a `some …:` too
        m = re.match(r'for every ([A-Z]\w*) (\w+)(?: with (.*))?$', ': '.join(about))
        if m:
            T, var, cond = m.groups()
            if m := re.match(r'([A-Z]\w*) new exists with (.*)$', effect):
                for i, env in self.every(T, var, cond):        # one new thing per thing that was there before
                    self.fill(m.group(1), self.free(m.group(1)), m.group(2), env)
                return
            if m := re.match(r'([\w.]+)\s*=\s*(.*)$', effect):
                for i, env in self.every(T, var, cond):
                    self.put(T, i, m.group(1).split('.')[1], m.group(2).strip(), env)
                return
        m = re.match(r'([A-Z]\w*) (\w+) exists with (.*)$', clause)
        if m:
            T, key, items = m.groups()
            self.fill(T, self.free(T) if key == 'new' else self.r.run(key, {}, 'term')[1], items, {})
            return
        m = re.match(r'([\w.]+)\s*=\s*(.*)$', clause)
        if not m:
            raise Wrong(f'effect {clause}')
        path, f = m.group(1).rsplit('.', 1)
        t, i = self.r.run(path, {}, 'term')
        if i is None:
            raise Skip('a field of nothing')
        self.put(t['T'], i, f, m.group(2).strip(), {})

    def every(self, T, var, cond):
        """the things that a `for every` is about, each with what its name then stands for"""
        for i in range(len(self.P['state'].get(T, []))):
            env = {var: (ty('ref', T), i)}
            if self.r.exists(T, i) and (not cond or self.r.run(cond, env, 'cond')):
                yield i, env

    def free(self, T):
        """the place of a new thing without a name of its own: the first that is free and waits for no name. With
        `strangers` a new person is none of those who are there as a person of another kind either"""
        P, post, records = self.P, self.post, self.spec.records
        kept = P.get('kept', {}).get(T, ())
        alike = [K for K in post if records[K]['person']] if records[T]['person'] and P.get('strangers') else [T]
        for j in range(len(post[T])):
            if j not in kept and not any(j < len(post[K]) and post[K][j]['exists'] for K in alike):
                return j
        raise Full(f'no place left for a new {T}')

    def fill(self, T, i, items, env):
        """this place gets a new thing with these fields: `size = 3, shelf, status open`"""
        if not self.P['state'][T][i]['exists']:
            self.unset.setdefault((T, i), set(self.spec.records[T]['fields']))
        self.post[T][i]['exists'] = True
        for item in split_top(items):
            im = re.match(r'(\w+)\s*=\s*(.*)$', item) or re.match(r'(\w+)\s+(\w+)$', item) or re.match(r'(\w+)$', item)
            f = im.group(1)
            self.put(T, i, f, im.group(2).strip() if im.lastindex == 2 else f, env)

    def value(self, ft, text, env):
        if ft['k'] == 'enum' and text in ft['vals']:
            return text
        if text == 'none':
            return None
        try:
            return self.r.run(text, env, 'term')[1]
        except Wrong:                                          # a yes/no field may get a condition, between brackets
            if ft['k'] != 'bool' or not (text.startswith('(') and text.endswith(')')):
                raise
            return self.r.run(text, env, 'cond')

    def put(self, T, i, f, text, env):
        """field f of this thing becomes what the text says"""
        ft, rec = self.spec.records[T]['fields'][f], self.post[T][i]
        a = self.value(ft, text, env)
        self.unset.get((T, i), set()).discard(f)
        if ft.get('opt'):
            rec[f + '?'] = a is not None
        if a is None:
            if not ft.get('opt'):
                raise Skip('an empty value for a field that is not optional')
        elif ft['k'] == 'period':
            rec[f + '.start'], rec[f + '.end'] = a
        elif ft['k'] == 'enum':
            rec[f] = {'enum': a}
        elif ft['k'] in ('ref', 'text'):
            rec[f] = {'el': 'Text' if ft['k'] == 'text' else self.r.sort_of(ft['T']), 'i': a}
        else:
            rec[f] = a
