"""The world of a spec in Z3: its kinds of things, the state before and after a command, the settings, and the counts and sums."""
import z3
from core.hints import meant, of_a_person
from reader import SpecError
from core.expr import Expr
from core.values import V, holds


RUN = [0]


class World:
    """Z3 sorts and one or more named states (pre, post). finite: {sort name: n} for a concrete example."""
    def __init__(self, spec, finite=None):
        self.spec = spec
        self.finite = finite
        RUN[0] += 1
        self.run = RUN[0]
        self.sorts = {'Person': z3.DeclareSort('Person'), 'Text': z3.DeclareSort('Text')}
        self.enums = {}
        self.input_enums = {}                             # (command, input, its values) -> the sort of an input that names its own values
        for T, d in spec.records.items():
            if not d['person']:
                self.sorts[T] = z3.DeclareSort(T)
        for T, d in spec.records.items():
            for f, ft in d['fields'].items():
                if ft['k'] == 'enum':
                    self.enums[(T, f)] = z3.EnumSort(f'{T}_{f}_{self.run}', ft['vals'])
        # a `!` in every name of its own making: no name in a spec can hold one, so two things never share a name
        self.settings = {n: z3.Int(f'set!{n}') for n in spec.settings}
        self.lists = {n: z3.Function(f'in!{n}', self.sorts['Person'], z3.BoolSort()) for n in spec.list_settings}
        self.now = z3.Int('now')
        self.actor = z3.Const('actor', self.sorts['Person'])
        self.clock = self.now, self.actor     # core/undone.py reads a second command: at another moment, given by another person
        self.states = {}
        self.fresh = 0
        self.read = 10**6       # expressions read so far (seven digits: same.py knows such a number in a name)
        self.totals, self.total_of = {}, {}   # counts and sums in proofs: see total()
        self.notes = set()
        self.opaque, self.nonneg_fn = {}, []
        self.texts = {}         # "a text" -> its value
        self.label = ''         # set by same.py, where two specs are read over one state

    def opaque_fn(self, name):
        if name not in self.opaque:
            d = self.spec.funcs[name]
            sorts = [self.zsort(self.spec._ftype([t], name)) for _, t in d['params']]
            ret = self.zsort(self.spec._ftype(d['body'].split()[:1], name))
            self.opaque[name] = z3.Function(f'opaque_{name}_{self.run}', *sorts, ret)
            if self.spec._ftype(d['body'].split()[:1], name).get('nonneg'):      # it gives a count: never below 0
                xs = [z3.Const(f'on_{name}_{i}', so) for i, so in enumerate(sorts)]
                self.nonneg_fn.append(z3.ForAll(xs, self.opaque[name](*xs) >= 0) if xs else self.opaque[name]() >= 0)
            self.notes.add(f'{name}() is an opaque glossary function: the checker knows nothing about its value (tested, not proved)')
        return self.opaque[name]

    def answer(self, name, args):
        """what a glossary function gives for these values. An empty value is an input of its own: what the function then gives has
        nothing to do with the value that may still stand under it"""
        fn = self.opaque_fn(name)
        given, there = [a.z for a in args], [a.present for a in args if a.present is not None]
        if not there:
            return fn(*given)
        some = lambda a: a.z if a.present is None else z3.If(a.present, a.z, z3.Const(f'under_{a.z.sort()}', a.z.sort()))
        whole = z3.Function(f'{fn.name()}!none', *[z.sort() for z in given], *[z.sort() for z in there], fn.range())(*map(some, args), *there)
        if self.spec._ftype(self.spec.funcs[name]['body'].split()[:1], name).get('nonneg'):
            whole = z3.If(whole < 0, 0, whole)
        return z3.If(z3.And(*there), fn(*given), whole)

    def rsort(self, T):
        if T in ('Person', 'Text'):
            return self.sorts[T]
        if T not in self.spec.terms:
            raise SpecError(f'unknown glossary term "{T}"')
        if self.spec.terms[T]['person']:
            return self.sorts['Person']
        if T not in self.sorts:
            raise SpecError(f'"{T}" has no fields, so nothing can be a {T}: give it at least one field')
        return self.sorts[T]

    def zsort(self, ft):
        k = ft['k']
        if k in ('int',):
            return z3.IntSort()
        if k == 'bool':
            return z3.BoolSort()
        if k == 'text':
            return self.sorts['Text']
        if k == 'enum':
            raise AssertionError
        if k == 'ref':
            return self.rsort(ft['T'])
        raise SpecError(f'no sort for {ft}')

    def state(self, tag):
        if tag in self.states:
            return self.states[tag]
        st = {'exists': {}, 'f': {}}
        for T, d in self.spec.records.items():
            S = self.rsort(T)
            st['exists'][T] = z3.Function(f'{tag}!{T}!exists!', S, z3.BoolSort())
            for f, ft in d['fields'].items():
                if ft['k'] == 'period':
                    st['f'][(T, f + '.start')] = z3.Function(f'{tag}!{T}!{f}!start', S, z3.IntSort())
                    st['f'][(T, f + '.end')] = z3.Function(f'{tag}!{T}!{f}!end', S, z3.IntSort())
                elif ft['k'] == 'enum':
                    st['f'][(T, f)] = z3.Function(f'{tag}!{T}!{f}', S, self.enums[(T, f)][0])
                else:
                    st['f'][(T, f)] = z3.Function(f'{tag}!{T}!{f}', S, self.zsort(ft))
                if ft.get('opt'):
                    st['f'][(T, f + '?')] = z3.Function(f'{tag}!{T}!{f}!set', S, z3.BoolSort())
        st['inside'] = {T: z3.Function(f'{tag}!{T}!inside!', self.rsort(T), self.rsort(T), z3.BoolSort())
                        for T in self.spec.trees}      # inside(x, y): x is inside y, at any depth
        self.states[tag] = st
        return st

    def tree_axioms(self, tag):
        """what "inside" means: the transitive closure of the tree field over things that exist. In a finite world without
        circles these facts fix it exactly; circles are ruled out by the built-in invariant T0."""
        out, st = [], self.state(tag)
        for T, f in self.spec.trees.items():
            S, R, E = self.rsort(T), st['inside'][T], st['exists'][T]
            up, has = st['f'][(T, f)], st['f'][(T, f + '?')]
            if self.finite:                            # a concrete example: follow the field, step by step
                els = self.elements(T)
                reach = {(a, b): z3.And(E(a), has(a), up(a) == b) for a in els for b in els}
                step = dict(reach)
                for _ in els[1:]:
                    reach = {(a, b): z3.Or(step[a, b], *[z3.And(step[a, c], reach[c, b]) for c in els]) for a, b in reach}
                out += [R(a, b) == c for (a, b), c in reach.items()]
                continue
            x, y, z = z3.Consts(f'tx_{T} ty_{T} tz_{T}', S)
            out += [z3.ForAll([x, y], z3.Implies(R(x, y), z3.And(E(x), E(y), has(x), z3.Or(y == up(x), R(up(x), y))))),
                    z3.ForAll([x], z3.Not(R(x, x))),
                    z3.ForAll([x], z3.Implies(z3.And(E(x), has(x)), R(x, up(x)))),
                    z3.ForAll([x, y, z], z3.Implies(z3.And(R(x, y), R(y, z)), R(x, z))),
                    z3.ForAll([x, y, z], z3.Implies(z3.And(R(x, y), R(x, z)), z3.Or(y == z, R(y, z), R(z, y))))]
        return out

    def field(self, tag, T, f, x):
        d = self.spec.records.get(T)
        if not d or f not in d['fields']:
            raise SpecError(f'"{T}" has no field "{f}"' + (meant(f, d['fields'] if d else ()) or of_a_person(f) * (T == 'Person')))
        ft = d['fields'][f]
        st = self.state(tag)
        there = st['f'][(T, f + '?')](x) if ft.get('opt') else None
        if ft['k'] == 'period':
            return V('period', (st['f'][(T, f + '.start')](x), st['f'][(T, f + '.end')](x)), present=there)
        if ft['k'] == 'enum':
            sort, cons = self.enums[(T, f)]
            return V('enum', st['f'][(T, f)](x), vals=dict(zip(ft['vals'], cons)), sort=sort, present=there)
        v = self.typed(ft, st['f'][(T, f)](x))
        v.present = there
        return v

    def typed(self, ft, z):
        k = ft['k']
        if k == 'ref':
            return V('rec', z, T=ft['T'])
        if k == 'text':
            return V('text', z)
        return V(k, z)

    def elements(self, T):
        return self.things(self.rsort(T))

    def things(self, S):
        name = next(n for n, SS in self.sorts.items() if SS == S)
        return [z3.Const(f'el_{name}_{i}', S) for i in range(self.finite[name])]

    def total(self, kind, tag, status, T, vs, body, term, env, inputs):
        """`count of (…)` or `sum of … over (…)` in a proof: a number that depends on the state and on the values its text
        takes from outside (a rule's input, the `b` of `every Box b`, `button.message`), and on nothing else. The same text
        about the same values in the same state is the same number. What a command does to it: Checker.link."""
        paths, vals = [], []                            # each value from outside, as it is written: b, button.message

        def at(parts):                                  # a name of this count, a value from outside, or a word
            n = parts[0]
            if n in vs:
                return (f'#{vs.index(n)}', *parts[1:])
            if n not in env and n not in inputs:
                return parts
            if parts not in paths:
                vals.append(Expr(self, env, tag, inputs).path(parts)); paths.append(parts)
            return (f'${paths.index(parts)}',)

        def outside(x):
            if not isinstance(x, tuple) or not x:
                return x
            i = {'q': 2, 'count': 1, 'sum': 2}.get(x[0]) if isinstance(x[0], str) else None
            if i is not None:                           # a name given again inside (`some Msg m: …`) would be read as both
                for v in x[i + 2]:
                    if v in env or v in inputs or v in vs:
                        raise SpecError(f'"{v}" already names something here: give the inner {x[i + 1]} another name')
                return tuple(y if i <= k < i + 3 else outside(y) for k, y in enumerate(x))
            if x[0] == 'path':
                return ('path', at(x[1]))
            if x[0] == 'words':
                one = lambda ws: tuple(at((w,))[0] for w in ws)
                return ('words', one(x[1]) if len(x[1]) == 1 else x[1], one(x[2]))
            if x[0] in ('num', 'text'):
                return x
            if x[0] == 'in':
                return ('in', outside(x[1]), x[2])
            return tuple(outside(y) for y in x)
        term2, body2 = outside(term), outside(body)
        return self._total(kind, tag, status, T, len(vs), body2, term2, vals)

    def _total(self, kind, tag, status, T, nvs, body, term, vals):
        flat = lambda v: list(v.z) if isinstance(v.z, (tuple, list)) else [v.z]
        actual = [z for v in vals for z in flat(v) + ([v.present] if v.present is not None else [])]
        shape = tuple((v.k, v.T, tuple(str(z.sort()) for z in flat(v)), v.present is not None) for v in vals)
        key = (kind, status, T, nvs, body, term, shape)
        d = self.totals.get(key) or self.new_total(key, vals, self.clock)
        now = self.now, self.actor
        if now != self.clock and self.asks_when(d, tag):        # `count of (Loan l: l.due < now)`: at another moment another number
            key += tuple(z.decl().name() for z in now)
            d = self.totals.get(key) or self.new_total(key, vals, now)
        fn = self.total_fn(d, tag)
        n = fn(*actual) if actual else fn()
        if any(v.present is not None for v in vals):    # all of them are there: the number of the plain text
            n = z3.If(z3.And(*[v.present for v in vals if v.present is not None]),
                      self._total(kind, tag, status, T, nvs, body, term,
                                  [V(v.k, v.z, T=v.T, vals=v.vals, sort=v.sort) for v in vals]), n)
        return n

    def new_total(self, key, vals, clock):
        self.notes.add('count of (…) and sum of … over (…) are numbers the checker does not add up: it knows how a '
                       'command changes them, not what they are')
        kind, status, T, nvs, body, term = key[:6]
        k, env, args = len(self.totals), {}, []
        for n, v in enumerate(vals):                    # the text is kept with a name of its own for each outside value
            cs = [z3.Const(f'of_{k}_{n}_{j}', z.sort()) for j, z in enumerate(v.z if isinstance(v.z, (tuple, list)) else [v.z])]
            there = z3.Bool(f'of_{k}_{n}_there') if v.present is not None else None
            env[f'${n}'] = V(v.k, tuple(cs) if isinstance(v.z, (tuple, list)) else cs[0], T=v.T, vals=v.vals, sort=v.sort,
                             present=there)
            args += cs + ([there] if there is not None else [])
        self.totals[key] = {'n': k, 'w': self, 'kind': kind, 'status': status, 'T': T, 'vs': [f'#{j}' for j in range(nvs)],
                            'body': body, 'term': term, 'env': env, 'inputs': {}, 'fn': {}, 'part': {}, 'args': args, 'clock': clock,
                            'xs': [z3.Const(f'of_{k}_x{j}', self.rsort(T)) for j in range(nvs)]}
        return self.totals[key]

    def asks_when(self, d, tag):
        """does this count or sum look at the time or at who gives the command, itself or in one inside it?"""
        todo, seen = [self.part(d, tag)], set()
        while todo:
            e = todo.pop()
            if e.get_id() in seen:
                continue
            seen.add(e.get_id())
            if any(e.eq(c) for c in self.clock):
                return True
            todo += [e.body()] if z3.is_quantifier(e) else e.children()
            if z3.is_app(e) and e.decl().name() in self.total_of:
                todo.append(self.part(*self.total_of[e.decl().name()]))
        return False

    def total_fn(self, d, tag):
        if tag not in d['fn']:
            d['fn'][tag] = z3.Function(f'abstract_{d["kind"]}{self.label}{d["n"]}_{tag}', *[a.sort() for a in d['args']], z3.IntSort())
            self.total_of[d['fn'][tag].name()] = (d, tag)
        return d['fn'][tag]

    def part(self, d, tag):
        """what one thing x adds to a count or sum in one state: 1 or its number when it is counted, 0 when it is not"""
        if tag not in d['part']:
            env, w = dict(d['env']), d['w']
            for v, x in zip(d['vs'], d['xs']):
                env[v] = V('rec', x, T=d['T'])
            held, (w.now, w.actor) = (w.now, w.actor), d['clock']
            try:
                e = Expr(w, env, tag, d['inputs'])
                c = e.cond(d['body'])
                c = z3.And(*[e.guard(d['status'], d['T'], x) for x in d['xs']], c)
                if d['kind'] == 'count':
                    d['part'][tag] = z3.If(c, 1, 0)
                else:
                    t = Expr(w, env, tag, d['inputs']).term(d['term'])
                    d['part'][tag] = z3.If(holds(c, t), t.z, 0)      # an empty number adds nothing
            finally:
                w.now, w.actor = held
        return d['part'][tag]
