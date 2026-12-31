"""What the proofs may lean on besides the rules: the invariants, what always holds, and what a command does to counts and sums."""
import itertools
import z3
import reader
from reader import SpecError
from core.expr import Expr
from core.texts import can_be_read
from core.effects import Effects


class Facts(Effects):
    """facts for the proofs, which names of the state a formula reads, and the search in small worlds"""
    def parts(self, e):
        """every application in a formula, also in what a count or sum in it adds up; None for a count that cannot be read"""
        seen, todo = set(), [e]
        while todo:
            a = todo.pop()
            if a.get_id() in seen:
                continue
            seen.add(a.get_id())
            if z3.is_quantifier(a):
                todo.append(a.body())
            elif z3.is_app(a):
                yield a
                todo += a.children()
                if a.decl().name() in self.w.total_of:          # a count or sum looks at what its text looks at
                    d, tag = self.w.total_of[a.decl().name()]
                    try:
                        todo.append(self.w.part(d, tag))
                    except SpecError:
                        yield None

    def reads(self, e):
        """the names of the parts of the state a formula looks at (`*`: a count in it cannot be read, so it may look at anything).
        A value of a choice is no part of the state, also one called `now`"""
        return {'*' if a is None else a.decl().name() for a in self.parts(e) if a is None or a.decl().kind() != z3.Z3_OP_DT_CONSTRUCTOR}

    def invariant_expr(self, inv, tag):
        e = Expr(self.w, {}, tag, {})
        return e.cond(reader.cond(inv['text'])), e.side

    def ref_invariants(self):
        """FLL semantics: a reference held by an existing thing always points to an existing thing (I0)."""
        w, out = self.w, []
        for T, d in self.s.records.items():
            for f, ft in d['fields'].items():
                if ft['k'] != 'ref' or ft['T'] not in self.s.records:
                    continue
                pair = []
                for tag in ('pre', 'post'):
                    st = w.state(tag)
                    x = z3.Const(f'r0_{T}_{f}_{tag}', w.rsort(T))
                    target = st['exists'][ft['T']](st['f'][(T, f)](x))
                    if ft.get('opt'):
                        target = z3.Or(z3.Not(st['f'][(T, f + '?')](x)), target)
                    pair.append(z3.ForAll([x], z3.Implies(st['exists'][T](x), target)))
                out.append(({'id': f'I0.{T}.{f}', 'rank': 'invariant', 'text': f'every {T}.{f} points to an existing {ft["T"]}'},
                            pair[0], pair[1], []))
        for T, d in self.s.records.items():            # N0: a count, date, moment or percent is never below 0
            for f, ft in d['fields'].items():
                if ft['k'] == 'period':                # and a period never ends before it starts
                    pair = []
                    for tag in ('pre', 'post'):
                        x, st = z3.Const(f'n0_{T}_{f}_{tag}', w.rsort(T)), w.state(tag)['f']
                        pair.append(z3.ForAll([x], z3.And(0 <= st[(T, f + '.start')](x),
                                                          st[(T, f + '.start')](x) <= st[(T, f + '.end')](x))))
                    out.append(({'id': f'N0.{T}.{f}', 'rank': 'technical', 'text': f'{T}.{f} never ends before it starts',
                                 'hint': f'it can give {T}.{f} an end before its start; reject that case'}, pair[0], pair[1], []))
                if ft['k'] != 'int' or not ft.get('nonneg'):
                    continue
                pair = []
                for tag in ('pre', 'post'):
                    x = z3.Const(f'n0_{T}_{f}_{tag}', w.rsort(T))
                    pair.append(z3.ForAll([x], w.state(tag)['f'][(T, f)](x) >= 0))
                out.append(({'id': f'N0.{T}.{f}', 'rank': 'technical', 'text': f'{T}.{f} is never below 0',
                             'hint': f'it can bring {T}.{f} below 0; reject that case'}, pair[0], pair[1], []))
        for T, f in self.s.trees.items():              # T0: a tree has no circles
            x = z3.Const(f't0_{T}', w.rsort(T))
            pre, post = [z3.ForAll([x], z3.Not(w.state(tag)['inside'][T](x, x))) for tag in ('pre', 'post')]
            out.append(({'id': f'T0.{T}.{f}', 'rank': 'invariant', 'text': f'no {T} is inside itself',
                         'hint': f'it can put a {T} inside itself; reject it when the new {f} is that {T} or is inside it'},
                        pre, post, []))
        return out

    def never_read(self):
        """a text that is trimmed or cut is never one that the spec writes otherwise: `" "` is not what is left of a trimmed text,
        nor "Stop it now" of one that is cut at 4. So a rule that asks for such a text can never apply"""
        return [v.z != c for types in self.input_types.values() for ft, v in types.values()
                if ft['k'] == 'text' and ('trimmed' in ft or 'cut' in ft)
                for t, c in self.w.texts.items() if not can_be_read(ft, t[1:-1])]

    def relation(self, text):
        """`where minimum ≤ maximum` as a formula"""
        e = Expr(self.w, {}, 'pre', {})
        c = e.cond(reader.cond(text))
        return z3.And(c, *e.side) if e.side else c

    def base(self, texts_too=True):
        """what holds before every command: time and settings are whole numbers ≥ 0, what "inside" means, two different
        texts differ, only "" is empty (texts_too), and how the settings relate (`where …`). That a count stays ≥ 0 afterwards is not assumed but proved (N0, with the references)."""
        w = self.w
        if not hasattr(self, '_base'):
            b = [w.now >= 0] + [v >= 0 for v in w.settings.values()]
            b += [w.settings[n] <= 1440 for n, d in self.s.settings.items() if d['clock']]
            b += [self.relation(r) for r in self.s.relations]
            self._base = b + w.tree_axioms('pre')
        texts = list(w.texts.values())
        empty = w.opaque.get('empty')                                      # (also when no rule here speaks of an empty text beside it)
        said = [empty(z) if t == '""' else z3.Not(empty(z)) for t, z in w.texts.items()] if empty is not None and texts_too else []
        return (self._base + said + ([z3.Distinct(*texts)] if len(texts) > 1 and not w.finite else [])
                + w.nonneg_fn + self.never_read())

    def link(self, eff, changes, things=None, tags=('pre', 'post')):
        """what a command does to each count and sum: the things it makes or sets a field of add what they are worth
        afterwards minus what they were worth before; every other thing must be worth the same, or nothing is said.
        `things` (kind -> its things) is for the cross-check: the same facts about a world with just these things, to be
        tried there against the numbers added up for real. `tags`: the state before the command and the one after it"""
        w, out, (first, last), own = self.w, [], tags, '' if tags == ('pre', 'post') else '!'
        for d in list(w.totals.values()):
            if len(d['vs']) != 1 or own and last not in d['fn']:
                continue
            try:
                before, after = w.part(d, first), w.part(d, last)
            except SpecError:                                       # reported where the text stands
                continue
            pre_fn, post_fn, x = w.total_fn(d, first), w.total_fn(d, last), d['xs'][0]
            args = d['args']
            call = lambda f, *more: f(*args, *more) if args or more else f()
            at = lambda part, y: z3.substitute(part, (x, y))

            def every(fact, *pats):                                 # for all the values it takes from outside
                return fact if things is not None or not args else z3.ForAll(args, fact, patterns=list(pats))

            def some(name, test):                                   # some thing passes the test: here is one
                if things is not None:
                    return z3.Or(*[test(e) for e in things[x.sort()]])
                return test(call(z3.Function(f'{name}{own}_{d["n"]}', *[c.sort() for c in args], x.sort())))
            a, b = call(post_fn), call(pre_fn)
            for tag, part, n in ((first, before, b), (last, after, a)):
                out.append(every(z3.Or(some(f'one_{tag}', lambda y: at(part, y) != 0), n == 0), n))   # no thing adds: it is 0
                below = some(f'low_{tag}', lambda y: at(part, y) < 0)
                if things is not None:              # a thing that counts makes it 1 or more; and a sum is at least each of
                    out += [z3.Or(at(part, e) <= n, below) for e in things[x.sort()]]   # its numbers, if none is below 0
                else:
                    there = w.state(tag)['exists'][d['T']](x)
                    out.append(z3.ForAll(args + [x], z3.Or(part <= n, below),
                                         patterns=[z3.MultiPattern(n, there) if args else there]))
            if not self.reads(after) & changes:                                 # the command changes nothing it looks at
                out.append(every(a == b, a, b))
                continue
            keys = []
            for k in self.touched.get(d['T'], []):
                if not any(k.eq(j) for j in keys):
                    keys.append(k)
            delta = []
            for n, k in enumerate(keys):
                dk = at(after, k) - at(before, k)
                delta.append(z3.If(z3.Or(*[k == j for j in keys[:n]]), 0, dk) if n else dk)
            total = b + (z3.Sum(delta) if delta else 0)
            unnamed = lambda o: z3.And(*[o != k for k in keys])     # a thing the command does not name
            out.append(every(z3.Or(some('other', lambda o: z3.And(unnamed(o), at(before, o) != at(after, o))), a == total), a, b))
            # many things change at once: if none of them is worth more, it does not go up; and the other way round
            out.append(every(z3.Or(some('other_less', lambda o: z3.And(unnamed(o), at(after, o) > at(before, o))), a <= total), a, b))
            out.append(every(z3.Or(some('other_more', lambda o: z3.And(unnamed(o), at(after, o) < at(before, o))), a >= total), a, b))
        return out

    def cross_links(self, cmd, eff, changes):
        """FLL_CROSS=1: what the checker believes a command does to counts and sums, tried against worlds of 2 and 3 things
        in which they are added up for real. Nothing else is assumed: not the invariants, not that the command is accepted."""
        if not self.w.totals:
            return
        for n in (2, 3):
            m = self.small_case(self.base() + [c for _, c in eff], sizes=(n,), limit=3000,
                                also=lambda small: [z3.Not(z3.And(*self.link(eff, changes, things=small)))])
            if m is not None:
                self.s.f('error', 'X0', f'{cmd}: what the checker believes this command does to a count or sum is false in a '
                                        f'world of {n} things of each kind (a fault in the checker)')
                return

    def sat_small(self, facts):
        """a possible case is easier to find in a world of 2, 3 or 4 things of each kind; one found there is a real case"""
        for n in (2, 3, 4):
            sol = z3.Solver(); sol.set(timeout=5000); sol.add(facts)
            for name, S in self.w.sorts.items():
                x = z3.Const(f'small_{name}', S)
                sol.add(z3.ForAll([x], z3.Or(*[x == z3.Const(f'small_{name}_{i}', S) for i in range(n)])))
            if sol.check() == z3.sat:
                return z3.sat
        return z3.unknown

    def small_case(self, facts, sizes=(2, 3, 4, 6), limit=5000, also=None):
        """a case in a world of a few things of each kind (2, 3, 4 or 6), where every count and sum is added up for real:
        such a case is a real one. Returns it, or None when none is found. `also(things)` gives more facts about that world.
        self.undecided counts the worlds in which the solver could not tell."""
        w = self.w
        for n in sizes:
            sol = z3.Solver(); sol.set(timeout=limit); sol.add(facts)
            small = {}
            for name, S in w.sorts.items():
                x = z3.Const(f'small_{name}', S)
                small[S] = [z3.Const(f'small_{name}_{i}', S) for i in range(n)]
                sol.add(z3.ForAll([x], z3.Or(*[x == e for e in small[S]])))
                if any(d['xs'][0].sort() == S for d in w.totals.values()):
                    sol.add(z3.Distinct(*small[S]))                 # each thing is added once
            for d in list(w.totals.values()):
                for tag in list(d['fn']):
                    try:
                        part, fn = w.part(d, tag), w.total_fn(d, tag)
                    except SpecError:
                        return None
                    exact = z3.Sum([z3.substitute(part, *zip(d['xs'], es))
                                    for es in itertools.product(small[d['xs'][0].sort()], repeat=len(d['xs']))])
                    sol.add(z3.ForAll(d['args'], fn(*d['args']) == exact) if d['args'] else fn() == exact)
            if also:
                sol.add(also(small))
            res = sol.check()
            if res == z3.sat:
                return sol.model()
            self.undecided += res == z3.unknown
        return None
