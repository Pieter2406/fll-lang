"""P9: a command that can never happen, however long the app is used.

P1 looks for one situation in which a command is accepted, and takes any situation that the invariants allow. No command may ever lead there:
when `approve` needs a sent order, and only `reopen` makes an order sent, which needs an approved one, then P1 is content with both.

So here we start where nothing exists and ask which commands can happen then, what those make and set, which commands can happen after that,
and so on until nothing new comes. Of each kind we keep whether there can be one, and of each choice, yes/no field and optional field which
values it can have. That is less than the whole situation, so more seems possible than is. Hence what is told is certain ("can never happen"),
and when nothing is told it is not proved that every command can happen.

A kind that no command here makes is taken as given: there may be any of them, with any values. So is a field that a new thing does not get.
"""
import z3
from core.proofs import solver
from core.undone import Undone

LIMIT = 2000               # milliseconds per question; no answer counts as "it is possible"


class Reached(Undone):
    """the last layer under the checker: from nothing, what can come up?"""
    def __init__(self, *args, **more):
        super().__init__(*args, **more)
        self.gives = {}                       # command -> what it sets, and the kinds it makes with the fields these get

    def command(self, cmd, inv_pre):
        k = super().command(cmd, inv_pre)
        if k is not None:
            self.gives.setdefault(cmd, (dict(self.assigns), dict(self.created)))
        return k

    def prove(self):
        super().prove()
        if not self.light and not any(level == 'error' for level, _, _ in self.s.findings):
            self.never_happens()

    def never_happens(self):
        s = self.s
        sure = not any(level == 'warn' and code in ('P0', 'P1', 'P3', 'P7') for level, code, _ in s.findings)
        starts = {c: self.base() + d['sides'] + [z3.Not(x) for _, x, _ in d['rejects']] + (d['inv_pre'] if sure else [])
                  for c, d in self.cmd_data.items() if c in self.gives}
        self.start_from_nothing(starts)
        waiting, happens = list(starts), []
        while True:
            before = len(waiting), sum(map(len, self.values.values()))
            cage = [c for _, c in self.cage()]
            for c in list(waiting):
                if solver(starts[c] + cage, LIMIT).check() != z3.unsat:
                    waiting.remove(c)
                    happens.append(c)
            for c in happens:
                self.leaves_behind(c, starts[c])
            if before == (len(waiting), sum(map(len, self.values.values()))):
                break
        for c in waiting:
            s.f('warn', 'P9', f'{c}: can never happen: starting from nothing, {self.why_not(starts[c])}')

    def start_from_nothing(self, starts):
        """self.there: the kinds that can be there; self.values: what each field can be. Only of what some rule looks at"""
        made = sorted({T for _, created in self.gives.values() for T in created})     # sorted: the solver is asked the same thing every time
        self.there = {T: False for T in made}
        asked = [c for cs in starts.values() for c in cs] + [g for assigns, _ in self.gives.values() for lst in assigns.values() for _, g, *_ in lst]
        looked = set().union(*map(self.reads, {c.get_id(): c for c in asked}.values()))      # most of them stand in every start: read those once
        self.values, self.can_be = {}, {}
        for (T, f), fn in self.w.state('pre')['f'].items():
            if T not in made or not looked & {fn.name(), '*'}:
                continue
            if fn.range() == z3.BoolSort():
                self.can_be[T, f] = {'yes': z3.BoolVal(True), 'no': z3.BoolVal(False)}
            elif (T, f) in self.w.enums:
                self.can_be[T, f] = dict(zip(self.s.records[T]['fields'][f]['vals'], self.w.enums[T, f][1]))
            else:
                continue
            self.values[T, f] = set()

    def cage(self):
        """[(what it is about, formula)]: no more things and values than were found until now"""
        st, out = self.w.state('pre'), []
        for T, there in self.there.items():
            if not there:
                x = z3.Const(f'none_{T}', self.w.rsort(T))
                out.append((T, z3.ForAll([x], z3.Not(st['exists'][T](x)))))
        for (T, f), can in self.can_be.items():
            if self.there[T] and self.values[T, f] < set(can):
                x = z3.Const(f'only_{T}', self.w.rsort(T))
                shown = st['f'][T, f + '?'](x) if (T, f + '?') in st['f'] else z3.BoolVal(True)
                out.append(((T, f), z3.ForAll([x], z3.Implies(z3.And(st['exists'][T](x), shown),
                                                              z3.Or(*[st['f'][T, f](x) == can[v] for v in can if v in self.values[T, f]])))))
        return out

    def leaves_behind(self, cmd, start):
        """what an accepted command makes and sets is possible from now on. (The thing of a `for every …` is a name like any other here, so the
        solver looks for one.)"""
        assigns, created = self.gives[cmd]
        for T in created:
            if not self.there[T] and self.possible(start, [z3.Or(*[g for _, g, *_ in assigns[T, '__exists']])]):
                self.there[T] = True
                for (U, f), can in self.can_be.items():
                    if U == T and f.rstrip('?') not in created[T]:          # the spec does not say what it gets
                        self.values[U, f] = set(can)
        for (T, f), can in self.can_be.items():
            for v in [v for v in can if v not in self.values[T, f]]:
                if any(self.possible(start, [g, value == can[v]]) for _, g, _, value, _ in assigns.get((T, f), [])):
                    self.values[T, f].add(v)

    def possible(self, start, more):
        return solver(start + [c for _, c in self.cage()] + more, LIMIT).check() != z3.unsat

    def why_not(self, start):
        """the few facts that stand in the way, in words"""
        sol, tags = solver(start, LIMIT, core=True), {}
        sol.set('core.minimize', True)
        for n, (about, c) in enumerate(self.cage()):
            tags[z3.Bool(f'cage_{n}')] = about
            sol.add(z3.Implies(z3.Bool(f'cage_{n}'), c))
        core = [tags[t] for t in sol.unsat_core()] if sol.check(*tags) == z3.unsat else []
        return ' and '.join(sorted(map(self.tell_cage, core or tags.values())))

    def tell_cage(self, about):
        if isinstance(about, str):
            return f'there is never a {about}'
        T, f = about
        only = [v for v in self.can_be[about] if v in self.values[about]]
        if f.endswith('?'):
            return f'{T}.{f[:-1]} is {"always" if only == ["yes"] else "never"} filled in'
        return f'{T}.{f} is only ever {" or ".join(only)}' if only else f'{T}.{f} never gets a value'
