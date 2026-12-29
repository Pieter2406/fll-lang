"""A case in which a proof fails, told in the words of the spec."""
import itertools, os, sys
import z3
from reader import SpecError
from core.facts import Facts


MOST = 6               # so many things are told, at most


class Told:
    """the words for the values of one model: the first Stay that is named is `Stay 1`, and it keeps that name"""
    def __init__(self, w, m):
        self.w, self.m = w, m
        self.seen = {}                                  # sort -> its values in the order they are named

    def ev(self, z):
        return self.m.eval(z, True)

    def true(self, z):
        return z3.is_true(self.ev(z))

    def name(self, z, T):
        vals, v = self.seen.setdefault(z.sort(), []), self.ev(z)
        if not any(v.eq(x) for x in vals):
            vals.append(v)
        person = z.sort() == self.w.sorts['Person']     # one person keeps one name, whatever it is here
        return f'{"Person" if person else T} {next(i for i, x in enumerate(vals) if v.eq(x)) + 1}'

    def named(self, x, T):
        """at the head of a thing: Person 1 as Worker"""
        return self.name(x, T) + (f' as {T}' if x.sort() == self.w.sorts['Person'] and T != 'Person' else '')

    def show(self, v):
        if v.present is not None and not self.true(v.present):
            return 'none'
        if v.k == 'period':
            return f'[{self.ev(v.z[0])}, {self.ev(v.z[1])})'
        if v.k == 'bool':
            return 'yes' if self.true(v.z) else 'no'
        if v.k == 'enum':
            return next((n for n, c in v.vals.items() if self.ev(v.z).eq(c)), '?')
        if v.k == 'text':
            return next((t for t, c in self.w.texts.items() if self.ev(c).eq(self.ev(v.z))), None) or self.name(v.z, 'text')
        if v.k in ('rec', 'person'):
            return self.name(v.z, v.T or 'Person')
        return str(self.ev(v.z))

    def field(self, tag, x, T, f):
        return self.show(self.w.field(tag, T, f, x))

    def thing(self, tag, x, T, fields):
        """`Stay 1 (dock Dock 1, status docked)`"""
        head = self.named(x, T)
        return head + (f' ({", ".join(f + " " + self.field(tag, x, T, f) for f in fields)})' if fields else '')


class Counterexamples(Facts):
    """a model of Z3 as `counterexample with stay=Stay 1; before: …; then: …`"""
    def cex(self, m, cmd, broken=None, told=None):
        """a counterexample in the spec's own words: the inputs, the things it is about before the command, what the command
        makes or changes, and the things for which the invariant `broken` no longer holds. `told`: the names given so far"""
        if os.environ.get('FLL_MODEL'):                 # FLL_MODEL=1 prints the whole Z3 model of a counterexample
            print(m, file=sys.stderr)
        w, told = self.w, told or Told(self.w, m)
        read = self.case_reads | (self.reads(broken) if broken is not None else set())
        out = [f'{n}={told.show(v)}' for n, v in self.inputs[cmd].items() if v.k in ('int', 'period', 'bool', 'enum', 'text', 'rec', 'person')]
        if 'actor' in read:
            out.append(f'actor={told.name(w.actor, "Person")}')
        if w.now.decl().name() in read:
            out.append(f'now={told.ev(w.now)}')
        text = 'counterexample with ' + (', '.join(out) if out else 'no inputs')
        try:
            for more in self.around(told, cmd, broken, read | self.changes):
                text += more
        except (SpecError, z3.Z3Exception, KeyError, StopIteration):
            pass                                        # the inputs alone are a counterexample too
        return text

    def around(self, told, cmd, broken, looks):
        """the settings, the things before the command and after it, and where the invariant breaks"""
        w, s = self.w, self.s
        fails = self.fails(told.m, broken) if broken is not None else []
        things = self.things_about(told, cmd, fails, looks)
        before, after = [], []
        for T, x in things[:MOST]:
            was, now = (told.true(w.state(tag)['exists'][T](x)) for tag in ('pre', 'post'))
            fields = list(s.records[T]['fields'])
            keep = [f for f in fields if self.looked_at(T, f, looks)]
            if not was and not now:
                before.append(f'no {told.named(x, T)}')
            if was:
                before.append(told.thing('pre', x, T, keep))
            if now and not was:
                after.append('new ' + told.thing('post', x, T, keep))
            elif now:
                after += [f'{told.name(x, T)}.{f} becomes {told.field("post", x, T, f)}' for f in fields
                          if told.field('pre', x, T, f) != told.field('post', x, T, f)]
        sets = [f'{n} {told.ev(z)}' for n, z in w.settings.items() if z.decl().name() in looks]
        if sets:
            yield '; settings: ' + ', '.join(sets)
        if before:
            yield '; before: ' + ', '.join(before) + (' and more' if len(things) > MOST else '')
        if after:
            yield '; then: ' + ', '.join(after)
        if fails:
            yield '; it no longer holds for ' + ' and '.join(sorted(told.named(x, T) for T, x in fails))

    def looked_at(self, T, f, looks):
        """is this field one of the parts of the state in `looks`?"""
        states = [self.w.state(tag) for tag in ('pre', 'post')]
        return (any(fn.name() in looks for st in states for (U, key), fn in st['f'].items() if U == T and key.split('.')[0].rstrip('?') == f)
                or self.s.trees.get(T) == f and any(st['inside'][T].name() in looks for st in states))

    def things_about(self, told, cmd, fails, looks):
        """[(kind, thing)] that a case is about, in this order: where the invariant breaks, the inputs, what the command makes or
        sets, what those point to, and the other things of a kind that the invariant or the rules read"""
        w, s, pre, ev = self.w, self.s, self.w.state('pre'), told.ev
        things = list(fails)
        things += [(v.T, ev(v.z)) for v in self.inputs[cmd].values()
                   if v.k == 'rec' and v.T in s.records and (v.present is None or told.true(v.present))]
        things += [(T, ev(key)) for T, keys in self.touched.items() for key in keys]
        for T, x in list(things):
            for f, ft in s.records[T]['fields'].items():
                if ft['k'] == 'ref' and ft['T'] in s.records and told.true(pre['exists'][T](x)):
                    v = w.field('pre', T, f, x)
                    if v.present is None or told.true(v.present):
                        things.append((ft['T'], ev(v.z)))
        for T in s.records:
            if any(fn.name() in looks for tag in ('pre', 'post') for (U, _), fn in w.state(tag)['f'].items() if U == T):
                things += [(T, x) for x in told.m.get_universe(w.rsort(T)) or [] if told.true(pre['exists'][T](x))]
        out = []
        for T, x in things:
            if T in s.records and x.sort() == w.rsort(T) and not any(T == U and x.eq(y) for U, y in out):
                out.append((T, x))
        return out

    def fails(self, m, inv):
        """the things for which `every … x: …` or `no … x, y: …` is false in this case"""
        if not (z3.is_quantifier(inv) and inv.is_forall()):
            return []
        n = inv.num_vars()
        sorts = [inv.var_sort(i) for i in range(n)]
        kinds = []
        for S in sorts:
            looks = self.reads(inv)                     # several kinds can be a Person: the one the invariant is about
            T = [T for T in self.s.records if self.w.rsort(T) == S
                 and any(self.w.state(tag)['exists'][T].name() in looks for tag in ('pre', 'post'))]
            if len(T) != 1 or not m.get_universe(S):
                return []
            kinds.append(T[0])
        for xs in itertools.islice(itertools.product(*[m.get_universe(S) for S in sorts]), 400):
            if z3.is_false(m.eval(z3.substitute_vars(inv.body(), *reversed(xs)), True)):
                out = []
                for T, x in zip(kinds, xs):
                    if not any(x.eq(y) for _, y in out):
                        out.append((T, x))
                return out
        return []
