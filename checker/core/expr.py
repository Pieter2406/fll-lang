"""What a condition or an expression of a spec means, as a Z3 formula about one state of the world."""
import functools
import z3
import reader
from core.hints import like, of_a_person
from reader import SpecError
from core.values import V, holds, joint


BUILTIN_FN = {'date', 'minute', 'weekday'}
KINDS = {'int': 'a number', 'bool': 'a yes/no', 'text': 'a text', 'enum': 'a choice', 'period': 'a period', 'person': 'a Person', 'rec': 'a thing'}


def say(e):
    """an expression in words, for a message"""
    return ('.'.join(e[1]) if e[0] == 'path' else str(e[1]) if e[0] in ('num', 'text') else f'{e[1]}(…)' if e[0] == 'call' else
            f'{e[0]} of (…)' if e[0] in ('count', 'sum') else '-' + say(e[1]) if e[0] == 'neg' else
            f'{say(e[1])}..{say(e[2])}' if e[0] == 'range' else f'{say(e[2])} {e[1]} {say(e[3])}')


class Expr:
    """what a condition or expression (the tuples of reader.py) means in one state"""
    def __init__(self, world, env, tag, inputs):
        self.w, self.env, self.tag, self.inputs = world, env, tag, inputs
        self.side = []          # side constraints (e.g. abstract counts >= 0)
        world.read += 1
        self.nr = world.read    # makes the names it gives its own; counted, so that the same spec asks the solver the same thing every time

    # conditions
    def cond(self, c):
        """`x is open or done`: whether `done` is another value of x or a condition of its own depends on what x can be. The
        grammar cannot know, so a test hands back the words that are no value of it, and they go on as conditions of their own."""
        ways = []
        for tests in c[1]:
            all_ = []
            for t in tests:
                z, more = self.test(t)
                all_.append(z)
                for w in more:
                    ways.append(all_)
                    all_ = [self.truth(('path', (w,)))]
            ways.append(all_)
        join = lambda op, zs: functools.reduce(op, zs)
        return join(z3.Or, [join(z3.And, w) for w in ways])

    def test(self, t):
        k, more = t[0], ()
        if k == 'not':
            z, more = self.test(t[1])
            z = z3.Not(z)
        elif k == 'paren':
            z = self.cond(t[1])
        elif k == 'q':
            z = self.quant(*t[1:])
        elif k == 'truth':
            z = self.truth(t[1])
        elif k == 'cmp':
            a = self.term(t[2])
            self.is_no_choice(a, *t[1:])
            z = self.compare(a, t[1], self.term(t[3]))
        elif k == 'overlaps':
            z = self.overlaps(self.term(t[1]), self.term(t[2]))
        elif k == 'in':
            z = self.member(self.term(t[1]), t[2])
        else:
            z, more = self.is_(self.term(t[1]), t[3])
            z = z3.Not(z) if t[2] else z
        return z, more

    def is_no_choice(self, a, op, left, right):
        """`l.status = out`: a value of a choice is asked with `is`"""
        n = right[1][0] if right[0] == 'path' and len(right[1]) == 1 else None
        if a.k == 'enum' and n and op in '=≠' and not any(n in there for there in (self.env, self.inputs, self.w.settings)):
            of = next((v for v in a.vals if v.lower() == n.lower()), None)
            raise SpecError(f'{say(left)} is a choice, and that is asked with `is`: ' + (f'write `{say(left)} is {"not " * (op == "≠")}{of}`' if of else
                            f'write `{say(left)} is {next(iter(a.vals))}`. It can be {", ".join(a.vals)}, and there is no "{n}"'))

    def truth(self, e):
        v = self.term(e)
        if v.k != 'bool':
            raise SpecError(f'expected a comparison after "{say(e)}"')
        return holds(v.z, v)

    def overlaps(self, a, b):
        if a.k == 'range' and b.k == 'range':      # closed ranges a..b
            return holds(z3.And(a.z[0] <= b.z[1], b.z[0] <= a.z[1]), a, b)
        if a.k != 'period' or b.k != 'period':
            raise SpecError('"overlaps" needs two periods or two ranges a..b')
        return holds(z3.And(a.z[0] < b.z[1], b.z[0] < a.z[1]), a, b)

    def member(self, a, n):
        if n not in self.w.lists:
            raise SpecError(f'"{n}" is not a list setting')
        if not z3.is_expr(a.z) or a.z.sort() != self.w.sorts['Person']:
            raise SpecError(f'"in {n}" needs a Person: a list setting holds people')
        return holds(self.w.lists[n](a.z), a)

    def known_kind(self, T):
        if T not in self.w.spec.records:
            raise SpecError(f'"{T}" is not a glossary record' + like(T, self.w.spec.records))

    def guard(self, status, T, x):
        g = self.w.state(self.tag)['exists'][T](x)
        if status:
            for f, ft in self.w.spec.records[T]['fields'].items():
                if ft['k'] == 'enum' and status in ft['vals']:
                    v = self.w.field(self.tag, T, f, x)
                    return z3.And(g, holds(v.z == v.vals[status], v))
            for param, phrase, body, term in self.w.spec.preds:      # an adjective from the glossary: "current"
                if phrase == [status.lower()]:
                    return z3.And(g, self.meaning(param, V('rec', x, T=T), body))
            raise SpecError(f'"{status}" is not a status value or glossary adjective of {T}')
        return g

    def meaning(self, param, v, body):
        sub = Expr(self.w, {param: v}, self.tag, {})   # a definition sees no command
        c = sub.cond(reader.cond(body))
        self.side += sub.side
        return c

    def quant(self, q, status, T, vs, body):
        self.known_kind(T)
        S = self.w.rsort(T)
        xs = [z3.Const(f'{v}_{self.nr}_{n}', S) for n, v in enumerate(vs)]
        saved = dict(self.env)
        for v, x in zip(vs, xs):
            self.env[v] = V('rec', x, T=T)
        body = self.cond(body)
        self.env = saved
        gs = [self.guard(status, T, x) for x in xs]
        if q == 'no two':
            return z3.ForAll(xs, z3.Implies(z3.And(xs[0] != xs[1], *gs), z3.Not(body)))
        if q == 'some':
            return z3.Exists(xs, z3.And(*gs, body))
        return z3.ForAll(xs, z3.Implies(z3.And(*gs), z3.Not(body) if q == 'no' else body))

    def is_(self, left, what):
        """(what `left is …` means, the words after `or` that are no value of left)"""
        words = what[-1] if what[0] == 'inside' else what[1] if what[0] == 'words' else None
        more = what[2] if what[0] == 'words' else ()
        for param, phrase, body, term in self.w.spec.preds:
            if words and [x.lower() for x in words] == phrase:
                return self.meaning(param, left, body), more
        if what[0] == 'inside':
            return self.inside(left, self.term(what[1])), ()
        if what[0] == 'expr':
            return self.compare(left, '=', self.term(what[1])), ()
        t = words[0]
        if len(words) > 1:
            if t in ('a', 'an') and len(words) == 2 and self.w.spec.records.get(words[1], {}).get('person'):
                return holds(self.w.state(self.tag)['exists'][words[1]](left.z), left), more
            raise SpecError(f'unknown word "{" ".join(words)}" (no line "x is {" ".join(words)} means …" in the glossary)')
        if left.k == 'enum' and t in left.vals:
            opts = [left.z == left.vals[t]]
            while more and more[0] in left.vals:
                opts.append(left.z == left.vals[more[0]]); more = more[1:]
            return holds(z3.Or(*opts) if len(opts) > 1 else opts[0], left), more
        if t == 'none':
            if left.present is None:
                raise SpecError('"is none" on something that is not optional')
            return z3.Not(left.present), more
        if t == 'known' and left.k in ('rec', 'person'):
            if left.k == 'person' or left.T not in self.w.spec.records:      # a Person is always known, when there is one
                return holds(z3.BoolVal(True), left), more
            return holds(self.w.state(self.tag)['exists'][left.T](left.z), left), more
        if t == 'given':                                   # an input that is not optional is always given
            return (left.present if left.present is not None else z3.BoolVal(True)), more
        if t == 'empty' and left.k == 'text':
            c = self.empty(left.z)                         # a text that is not there is empty too
            return (c if left.present is None else z3.Or(z3.Not(left.present), c)), more
        return self.compare(left, '=', self.path((t,))), more

    def empty(self, z):
        if 'empty' not in self.w.opaque:
            self.w.opaque['empty'] = z3.Function(f'opaque_empty_{self.w.run}', self.w.sorts['Text'], z3.BoolSort())
        return self.w.opaque['empty'](z)

    def inside(self, a, b):
        if a.k != 'rec' or a.T not in self.w.spec.trees:
            raise SpecError(f'"inside" needs a tree field: {a.T or a.k} has none (write "<field> optional {a.T or "Thing"} tree")')
        if b.k != 'rec' or b.T != a.T:
            raise SpecError(f'"inside" compares two of the same tree: a {a.T} with a {b.T or b.k}')
        return holds(self.w.state(self.tag)['inside'][a.T](a.z, b.z), a, b)

    def compare(self, a, op, b):
        """an empty value equals nothing (not even another empty one) and is not before or after anything; `≠` is always
        the opposite of `=`"""
        if op == '≠':
            return z3.Not(self.compare(a, '=', b))
        return holds(self.same_kind(a, op, b), a, b)

    def same_kind(self, a, op, b):
        if a.k == 'period' or b.k == 'period':
            if op == '=' and a.k == b.k:
                return z3.And(a.z[0] == b.z[0], a.z[1] == b.z[1])
            raise SpecError('periods can only be compared with = or ≠ (use .start / .end)')
        if a.k in ('rec', 'person') and b.k in ('rec', 'person'):
            if a.z.sort() != b.z.sort():
                raise SpecError(f'comparing {a.T or "Person"} with {b.T or "Person"}')
        elif a.k != b.k:
            raise SpecError(f'comparing {KINDS.get(a.k, a.k)} with {KINDS.get(b.k, b.k)}')
        elif a.z.sort() != b.z.sort():
            raise SpecError('comparing values of two different lists (give the input the type of the field: write only its name)')
        if op in ('<', '≤', '>', '≥') and a.k != 'int':
            raise SpecError(f'"{op}" on {KINDS.get(a.k, a.k)}')
        return {'=': lambda: a.z == b.z, '<': lambda: a.z < b.z,
                '≤': lambda: a.z <= b.z, '>': lambda: a.z > b.z, '≥': lambda: a.z >= b.z}[op]()

    # expressions
    def term(self, e):
        k = e[0]
        if k == 'path':
            return self.path(e[1])
        if k == 'num':
            return V('int', z3.IntVal(e[1]))
        if k == 'text':
            return self.quoted(e[1])
        if k == 'range':
            a, b = self.term(e[1]), self.term(e[2])
            self.need_int(a, b, '..')
            return V('range', (a.z, b.z), present=joint(a, b))
        if k == 'neg':
            a = self.term(e[1]); self.need_int(a, a, '-')
            return V('int', -a.z, present=a.present)
        if k == 'sum2':
            a, b = self.term(e[2]), self.term(e[3])
            self.need_int(a, b, e[1])
            return V('int', self.reckon(e[1], a, b), present=joint(a, b))
        return self.count(*e[1:]) if k == 'count' else self.sum(*e[1:]) if k == 'sum' else self.call(*e[1:])

    def reckon(self, op, a, b):
        if op in '+-×':
            return a.z + b.z if op == '+' else a.z - b.z if op == '-' else a.z * b.z
        z = a.z / b.z if op == '÷' else a.z % b.z
        if not (z3.is_int_value(b.z) and b.z.as_long() > 0):     # rounded down, also when b is below 0
            z = z3.If(b.z >= 0, z, -a.z / -b.z if op == '÷' else -(-a.z % -b.z))
        return z

    def need_int(self, a, b, op):
        if a.k != 'int' or b.k != 'int':
            raise SpecError(f'"{op}" needs whole numbers')

    def quoted(self, t):
        if t not in self.w.texts:              # the same text is one value; two different texts differ (base)
            self.w.texts[t] = z3.Const(f'lit_{len(self.w.texts)}', self.w.sorts['Text'])
        c = self.w.texts[t]
        if t == '""':                          # the empty text is empty
            self.side.append(self.empty(c))
        return V('text', c)

    def count(self, status, T, vs, body):
        self.known_kind(T)
        saved = dict(self.env)
        S = self.w.rsort(T)
        if self.w.finite:                      # a concrete example: count exactly over its things
            total = []
            for el in self.w.elements(T):
                self.env[vs[0]] = V('rec', el, T=T)
                total.append(z3.If(z3.And(self.guard(status, T, el), self.cond(body)), 1, 0))
            self.env = saved
            return V('int', z3.Sum(total) if total else z3.IntVal(0))
        for v in vs:
            self.env[v] = V('rec', z3.Const(f'{v}_cnt_{self.nr}', S), T=T)
        self.cond(body)       # checked for words and types here; its number comes from World.total
        self.guard(status, T, self.env[vs[0]].z)
        self.env = saved
        n = self.w.total('count', self.tag, status, T, vs, body, None, self.env, self.inputs)
        self.side.append(n >= 0)
        return V('int', n)

    def sum(self, term, status, T, vs, body):
        self.known_kind(T)
        saved = dict(self.env)
        for v in vs:
            self.env[v] = V('rec', z3.Const(f'{v}_sum_{self.nr}', self.w.rsort(T)), T=T)
        self.cond(body)
        self.guard(status, T, self.env[vs[0]].z)
        if self.term(term).k != 'int':
            raise SpecError('"sum of" needs a whole number before "over"')
        if self.w.finite:                      # a concrete example: add up exactly
            total = []
            for el in self.w.elements(T):
                self.env[vs[0]] = V('rec', el, T=T)
                t = self.term(term)
                c = self.cond(body)
                total.append(z3.If(holds(z3.And(self.guard(status, T, el), c), t), t.z, 0))   # empty adds nothing
            self.env = saved
            return V('int', z3.Sum(total) if total else z3.IntVal(0))
        self.env = saved
        return V('int', self.w.total('sum', self.tag, status, T, vs, body, term, self.env, self.inputs))

    def call(self, n, args):
        d = self.w.spec.funcs.get(n)
        if n not in ('min', 'max') and not d and n not in BUILTIN_FN:
            raise SpecError(f'unknown word "{n}" (no function of the glossary)' + like(n, [*self.w.spec.funcs, 'min', 'max', *BUILTIN_FN]))
        args = [self.term(a) for a in args]
        if n in ('min', 'max'):                # of two or more numbers
            if len(args) < 2:
                raise SpecError(f'{n}() takes two or more numbers')
            a = args[0]
            for b in args[1:]:
                self.need_int(a, b, n)
                a = V('int', z3.If(a.z <= b.z, a.z, b.z) if n == 'min' else z3.If(a.z >= b.z, a.z, b.z), present=joint(a, b))
            return a
        if not d:
            if len(args) != 1 or args[0].k != 'int':
                raise SpecError(f'{n}() needs a moment')
            a = args[0]
            return V('int', {'date': a.z / 1440, 'minute': a.z % 1440, 'weekday': (a.z / 1440 + 3) % 7}[n], present=a.present)
        if len(args) != len(d['params']):
            raise SpecError(f'{n}() takes {len(d["params"])} inputs')
        if d['how'] == 'means':
            sub = Expr(self.w, {p[0]: a for p, a in zip(d['params'], args)}, self.tag, {})
            v = sub.value(reader.value(d['body']))
            self.side += sub.side
            return v
        return self.w.typed(self.w.spec._ftype([d['body']], n), self.w.answer(n, args))

    def value(self, v, asked=False):
        """a value: an expression, or a condition as yes/no. `(a.done)` can be both: an expression first, or (asked) a condition"""
        cond, expr = v[1:3]
        if cond and (asked or expr is None):
            try:
                return V('bool', self.cond(cond))
            except SpecError:
                if expr is None:
                    raise
        return self.term(expr)

    def path(self, parts):
        n = parts[0]
        if n in self.env:
            v = self.env[n]
        elif n in self.inputs:
            v = self.inputs[n]
        elif n in ('yes', 'no'):
            v = V('bool', z3.BoolVal(n == 'yes'))
        elif n == 'actor':
            v = V('person', self.w.actor)
        elif n == 'now':
            v = V('int', self.w.now)
        elif n == 'today':
            v = V('int', self.w.now / 1440)
        elif n in self.w.settings:
            v = V('int', self.w.settings[n])
        elif self.w.spec.records.get(n, {}).get('person'):
            raise SpecError(f'unknown word "{n}": that is a kind of person. Write `is {"an" if n[0] in "AEIOU" else "a"} {n}`')
        else:
            raise SpecError(f'unknown word "{n}" (not an input, setting, name or keyword)' + like(n, [*self.env, *self.inputs, *self.w.settings]))
        for f in parts[1:]:
            if v.k == 'period' and f in ('start', 'end'):
                v = V('int', v.z[0] if f == 'start' else v.z[1], present=v.present)
            elif v.k == 'rec':
                owner, v = v, self.w.field(self.tag, v.T, f, v.z)
                v.present = joint(owner, v)            # a field of nothing is empty too
            else:
                raise SpecError(f'".{f}" on {KINDS.get(v.k, v.k)}' + of_a_person(f) * (v.k == 'person'))
        return v
