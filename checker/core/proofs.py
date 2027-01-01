"""The proofs P0 to P7 of a spec, one command at a time.

prove() goes through them in this order; each has a function of its own, and puts what it found in spec.findings:
  P0 holds_at_start    P2 dead_rules    P5 never_alone    P1 acceptable    P7 one_meaning    P6 fixed_fields    P3, P4 kept
P8, what an undo puts back, comes after these: undone.py.
"""
import dataclasses, itertools, os
import z3
from reader import SpecError
from core.counterexample import Counterexamples
from core.effort import LATE, SECOND, Solver
from core.patience import spread, tell

MANY = 40                  # from so many commands on, the proofs are made in four processes side by side
APART = None               # what these work on: (the checker, its commands, the invariants)


def solver(facts, limit, core=False):
    """a solver with these facts that gives up after about so many milliseconds of work; `core`: it can say which facts it needed"""
    sol = Solver(limit)
    if core:
        sol.set(unsat_core=True)
    sol.add(facts)
    return sol


@dataclasses.dataclass
class Command:
    """what the proofs about one command share"""
    name: str
    rejects: list           # (rule, the condition under which it refuses, side constraints)
    eff: list               # (rule id or 'frame', constraint on the state after it)
    base: object            # Facts.base: what holds in every world. A function: it says more when a proof reads a text for the first time
    before: list            # what holds before this command: the invariants, the kinds of its inputs
    changes: set            # the names of the parts of the state it can change

    def __post_init__(self):
        self.accepted = [z3.Not(c) for _, c, _ in self.rejects]
        self.known = [z3.Not(c) for r, c, _ in self.rejects if str(r.get('tmpl')).startswith('Exists')]     # its `known` things are there
        self.after = [c for _, c in self.eff]

    @property
    def start(self):
        """what a proof may take for granted before the command"""
        return self.base() + self.before


def _apart(n):
    """in a process of its own: (what it found about command n, the rules that a proof relies on, how often the clock stopped it, what it breaks)"""
    ch, ks, invs = APART
    was, findings, late = dict(vars(ch)), ch.s.findings, LATE[0]
    ch.s.findings, ch.protected, ch.broke, ch.kept_for = [], set(), [], None
    vars(ch).update(ks[n].read)
    try:
        ch.about(ks[n], invs)
        return ch.s.findings, ch.protected, LATE[0] - late, ch.broke
    finally:                                                   # where a system has no processes of this kind, the next one is done here too
        vars(ch).update(was)
        ch.s.findings, LATE[0] = findings, late


class Proofs(Counterexamples):
    broke = ()                 # in _apart: the ids of the invariants that this command can break
    kept_for = None            # lacking.py puts ({command: Command}, [(Command, invariant, its formula after it, the case)]) here before run().
                               # Only then: what is kept alive changes the order in which the solver sees things, and so the cases it gives

    def prove(self):
        s = self.s
        invs = self.invariants()
        if not self.light:
            self.holds_at_start(invs)
        invs = self.ref_invariants() + invs
        inv_pre = [p for _, p, _, _ in invs] + [x for *_, sd in invs for x in sd]
        names = [n for n in s.commands if n in self.inputs]
        if len(names) >= MANY and not self.light and not os.environ.get('FLL_CROSS'):
            return self.side_by_side([k for k in (self.command_apart(n, inv_pre) for n in names) if k is not None], invs)
        for name in names:
            tell(f'proving {name}', list(s.commands).index(name) + 1, len(s.commands))
            k = self.command(name, inv_pre)
            if k is None or self.light:
                continue
            if self.kept_for:
                self.kept_for[0][name] = k
            self.about(k, invs)

    def about(self, k, invs):
        """all proofs of one command"""
        self.dead_rules(k)
        self.never_alone(k)
        self.some_can_apply(k)
        self.acceptable(k)
        self.fixed_fields(k)
        self.kept(k, invs)

    def command_apart(self, name, inv_pre):
        """the Command, which also keeps all that reading it left on this checker: the next one is read over that"""
        before = dict(vars(self))
        k = self.command(name, inv_pre)
        if k is not None:
            k.read = {n: v for n, v in vars(self).items() if before.get(n) is not v}
        return k

    def side_by_side(self, ks, invs):
        """the same for many commands, in four processes. It is the number of commands that decides it and never the computer, and which process gets
        which command is fixed: so a spec gets the same answer everywhere (F25)"""
        global APART
        APART = self, ks, invs
        try:
            got = spread('proving the actions', _apart, range(len(ks)), how='fork')
        finally:
            APART = None
        for findings, protected, late, _ in got:
            self.s.findings += findings
            self.protected |= protected
            LATE[0] += late
        if self.kept_for:                                      # a case is no plain data, so what broke is asked once more here
            self.kept_for[0].update({k.name: k for k in ks})
            for k, (*_, broke) in zip(ks, got):
                vars(self).update(k.read)
                linked = self.looks(k, invs) if broke else None
                for inv, ipre, ipost, isd in (x for x in invs if x[0]['id'] in broke):
                    inv.update(reads=self.reads(ipost), blob=ipost.sexpr() + ipre.sexpr())
                    res, sol, _, real, _ = self.induction(k, inv, ipost, isd, linked)
                    if res == z3.sat:
                        self.kept_for[1].append((k, inv, ipost, sol.model() if real is None else real))

    # ---- what the proofs are about
    def invariants(self):
        """[(invariant, its formula before the command, after it, side constraints)] of those that can be read"""
        out = []
        for inv in self.s.invariants:
            try:
                pre, ps = self.invariant_expr(inv, 'pre')
                post, qs = self.invariant_expr(inv, 'post')
                out.append((inv, pre, post, ps + qs))
            except SpecError as e:
                self.s.f('error', 'T2', f'{inv["id"]}: {e}')
        return out

    def refusals(self, cmd):
        """[(rule, the condition under which it refuses, side constraints)] of a command, also who may give it"""
        out = []
        for r in self.cmd_rules[cmd]:
            if r['kind'] != 'reject':
                continue
            try:
                c, side = self.rule_cond(r)
                out.append((r, c, side))
            except SpecError as e:
                self.s.f('error', 'T3', f'{r["id"]}: {e}')
        who = self.roles_rule(cmd)
        if who is not None:
            out.append(({'id': f'by@{cmd}', 'rank': 'mandatory', 'reason': 'forbidden'}, who, []))      # as `new` and `known`: no rank can be written on it
        return out

    def command(self, cmd, inv_pre):
        """the Command that the proofs work on, also kept in self.cmd_data for the other tools; None when its effects cannot be read"""
        rejects = self.refusals(cmd)
        try:
            eff = self.effects(cmd)
            made = [(T, g, key, tag[1] if tag else None) for (T, f), lst in self.assigns.items() if f == '__exists'
                    for _, g, key, _, tag in lst if z3.is_app(key) and key.decl().name().startswith('new!')]
        except SpecError as e:
            self.s.f('error', 'T4', f'{cmd}: {e}')
            return None
        sides = [x for _, _, sd in rejects for x in sd]
        for ft, v in self.input_types[cmd].values():          # inputs have their glossary type
            if ft.get('nonneg') and v.k == 'int':
                sides.append(v.z >= 0)
            if v.k == 'period':
                sides += [v.z[0] >= 0, v.z[1] >= 0]           # an input period may be backwards: the spec rejects it
        self.cmd_data[cmd] = {'rejects': rejects, 'eff': eff, 'sides': sides, 'inv_pre': inv_pre,
                              'events': self.events, 'made': made}
        return Command(cmd, rejects, eff, self.base, inv_pre + sides, self.changes)

    # ---- P0
    def holds_at_start(self, invs):
        """induction starts where nothing exists yet; there every count and sum is 0"""
        w, empty = self.w, []
        for T in self.s.records:
            x = z3.Const(f'p0_{T}', w.rsort(T))
            empty.append(z3.ForAll([x], z3.Not(w.state('pre')['exists'][T](x))))
        for d in list(w.totals.values()):
            fn = w.total_fn(d, 'pre')
            empty.append(z3.ForAll(d['args'], fn(*d['args']) == 0) if d['args'] else fn() == 0)
        for inv, pre, _, sd in invs:
            res = solver(self.base() + empty + sd + [z3.Not(pre)], 20000).check()
            if res == z3.sat:
                self.s.f('error', 'P0', f'{inv["id"]} does not hold at the start, when nothing exists yet: it is no invariant '
                                        f'(say it about every thing, or make it a rule)')
            elif res == z3.unknown:
                self.s.f('warn', 'P0', f'{inv["id"]}: the solver could not decide whether it holds at the start')

    # ---- P2 and P5
    def dead_rules(self, k):
        """P2: a rule that can never apply"""
        for r, c, _ in k.rejects:
            res = solver(k.start + ([] if str(r.get('tmpl')).startswith('Exists') else k.known) + [c], 20000).check()
            if res == z3.unsat and r['id'].startswith('by@'):
                self.s.f('info', 'P2', f'{k.name}: the roles after "by" cover every Person, so nobody is forbidden')
            elif res == z3.unsat:
                self.s.f('error', 'P2', f'{r["id"]}: can never apply (dead rule): its condition is impossible')
            elif res == z3.unknown:
                self.s.f('warn', 'P2', f'{r["id"]}: the solver could not decide whether it can apply')

    def never_alone(self, k):
        """P5: a reason that can never be the only one. A rule that repeats a lower-ranked one on purpose (to protect a
        guarantee) is not redundant"""
        for r1, c1, _ in k.rejects:
            if r1['id'].startswith('by@') or r1.get('tmpl'):
                continue
            cover = [(r2, c2) for r2, c2, _ in k.rejects if r2 is not r1 and r2['reason'] != r1['reason']
                     and not r2['id'].startswith('by@') and self.rank.get(r2['rank'], 0) >= self.rank.get(r1['rank'], 0)]
            if not cover or solver(k.start + k.known + [c1] + [z3.Not(c2) for _, c2 in cover], 5000).check() != z3.unsat:
                continue
            hit = next((r2 for r2, c2 in cover if solver(k.start + k.known + [c1, z3.Not(c2)], 5000).check() == z3.unsat), None)
            names = f'{hit["id"]} ({hit["reason"]})' if hit else 'one of the other rules'
            self.s.f('warn', 'P5', f'{k.name}: {r1["id"]} ({r1["reason"]}) is never the only reason: whenever it applies, '
                                   f'{names} applies too. Drop it, or merge the reasons')

    def some_can_apply(self, k):
        """P2 for the command as a whole, when nothing was found"""
        n = sum(1 for r, _, _ in k.rejects if not r['id'].startswith('by@'))
        if n and not any(code == 'P2' and level in ('error', 'warn') and k.name in msg for level, code, msg in self.s.findings):
            self.s.f('ok', 'P2', f'{k.name}: each of its {n} reject rules can apply (no dead rules)')

    # ---- P1 and P7
    def acceptable(self, k):
        """P1: the command can be accepted, and its effects never contradict each other. Then P7"""
        s = self.s
        if solver(k.start + k.accepted, 20000).check() == z3.unsat:
            s.f('error', 'P1', f'{k.name}: can never be accepted (the reject rules cover every case{self.together(k)})')
            return
        sol = solver(k.start + k.accepted, 5000, core=True)
        tags = {}
        for n, (rid, c) in enumerate(k.eff):
            t = z3.Bool(f'eff_{n}'); tags[t] = rid; sol.add(z3.Implies(t, c))
        res = sol.check(*tags)
        if res == z3.unknown:
            res = self.sat_small(k.start + k.accepted + k.after)
            if res == z3.unknown:
                sol.within(20000); res = sol.check(*tags)
        if res == z3.unsat:
            core = sorted({tags[t] for t in sol.unsat_core() if tags[t] != 'frame'})
            s.f('error', 'P1', f'{k.name}: its `then` rules contradict each other: {", ".join(core)}')
        elif res == z3.sat:
            s.f('ok', 'P1', f'{k.name}: can be accepted, and its effects never contradict')
        else:
            s.f('warn', 'P1', f'{k.name}: the solver could not decide whether its effects contradict')
        self.two_values(k.name, self.written, k.start + k.accepted + [c for _, c in self.facts])
        self.one_meaning(k)

    def together(self, k):
        """`: B2, B8`, the rules that leave no case open together"""
        sol, tags = solver(k.start, 20000, core=True), {}
        for n, (r, _, _) in enumerate(k.rejects):
            tags[z3.Bool(f'rule_{n}')] = r['id']
        sol.add([z3.Implies(t, c) for t, c in zip(tags, k.accepted)])
        core = {tags[t] for t in sol.unsat_core()} if sol.check(*tags) == z3.unsat else set()
        return f': {", ".join(r["id"] for r, _, _ in k.rejects if r["id"] in core)}' if core else ''

    def one_meaning(self, k):
        """P7: a new thing's name is free, and a field is set on a thing that is there"""
        todo = [(g, self.w.state('pre')['exists'][T](key), f'{rid} can make a {T} that exists already, and would overwrite it: '
                 f'apply Unique({T}) on {k.name}, or reject that case') for rid, g, key, T in self.makes]
        todo += [(g, z3.Not(there), f'{rid} sets a field of {txt}, which can be empty: write "when {txt} is not none, …"')
                 for rid, g, there, txt in self.through]
        for g, bad, msg in todo:
            res = solver(k.start + k.accepted + [g, bad], 10000).check()
            if res == z3.sat:
                self.s.f('error', 'P7', f'{k.name}: {msg}')
            elif res == z3.unknown:
                self.s.f('warn', 'P7', f'{k.name}: the solver could not decide: {msg}')

    def two_values(self, cmd, written, accepted):
        """P1 for every case, not just one: no accepted command gives one field of one thing two values, for example because
        two of its inputs name the same thing. In such a case there is no after-state, so the proofs would say nothing."""
        def of(bound, *es):                             # `for every …`: each of its things on its own
            if bound is None:
                return es
            b = bound[1] if isinstance(bound, tuple) else bound
            one = z3.FreshConst(b.sort())
            return [z3.substitute(e, (b, one)) for e in es]
        bad = set()
        for (T, f), lst in written.items():
            for (r1, *a), (r2, *b) in itertools.combinations(lst, 2):
                (g1, k1, v1), (g2, k2, v2) = of(a[-1], *a[:-1]), of(b[-1], *b[:-1])
                if v1.eq(v2):
                    continue
                sol = Solver(5000)
                sol.add(accepted + [g1, g2, k1 == k2, v1 != v2])
                res = sol.check()
                if res != z3.unsat:
                    bad.add((T, f.split('.')[0].rstrip('?'), ' and '.join(sorted({r1, r2})), res == z3.sat))
        for T, f, rules, sure in sorted(bad):
            if sure:
                self.s.f('error', 'P1', f'{cmd}: {rules} can give {T}.{f} two values at once, when two names stand for the '
                                        f'same {T}: reject that case')
            else:
                self.s.f('warn', 'P1', f'{cmd}: the solver could not decide whether {rules} can give {T}.{f} two values')

    # ---- P6
    def fixed_fields(self, k):
        """P6: once a thing exists, a fixed field never changes"""
        s, pre, post = self.s, self.w.state('pre'), self.w.state('post')
        for T, d in s.records.items():
            for f, ft in d['fields'].items():
                if not ft.get('fixed'):
                    continue
                keys = [q for q in pre['f'] if q[0] == T and q[1].split('.')[0].rstrip('?') == f]
                if any(post['f'][q].name() in k.changes for q in keys):         # a rule of this command sets it
                    x = z3.Const(f'fx_{T}_{f}', self.w.rsort(T))
                    same = z3.And(*[post['f'][q](x) == pre['f'][q](x) for q in keys])
                    res = solver(k.start + k.accepted + k.after + [pre['exists'][T](x), z3.Not(same)], 20000).check()
                else:
                    res = z3.unsat
                if res == z3.unsat:
                    s.f('ok', 'P6', f'{T}.{f} stays fixed under {k.name} (proved)')
                elif res == z3.sat:
                    s.f('error', 'P6', f'{T}.{f} is fixed, but {k.name} can change it for a {T} that exists')
                else:
                    s.f('warn', 'P6', f'{T}.{f} with {k.name}: the solver could not decide')

    # ---- P3 and P4
    def kept(self, k, invs):
        """P3: every invariant is kept by every accepted command (induction). P4: by rules of its own rank or higher"""
        linked = self.looks(k, invs)
        if os.environ.get('FLL_CROSS'):
            self.cross_links(k.name, k.eff, k.changes)
        for inv, ipre, ipost, isd in invs:
            if 'reads' not in inv:
                inv['reads'] = self.reads(ipost)
            if not inv['reads'] & (k.changes | {'*'}):         # the command changes nothing the invariant looks at
                self.cross(k, inv, ipost, isd)
                if not inv['id'].startswith('N0.'):
                    self.s.f('ok', 'P3', f'{inv["id"]} is kept by {k.name} (proved; relies on no rule (the effects alone keep it))')
                continue
            if 'blob' not in inv:
                inv['blob'] = ipost.sexpr() + ipre.sexpr()
            res, sol, tags, real, counted = self.induction(k, inv, ipost, isd, linked)
            if res == z3.unsat:
                if counted:                                    # (a proof without counts cannot fail in a small world)
                    self.cross(k, inv, ipost, isd)
                self.relies_on(k, inv, self.used_rules(inv, sol, tags, counted))
            elif res == z3.sat:
                self.broken(k, inv, ipost, sol, real)
            else:
                self.s.f('warn', 'P3', f'{inv["id"]} with {k.name}: the solver could not decide (timeout)')

    def looks(self, k, invs):
        """what this command and its refusals look at, for all that is asked about it; gives what it does to counts and sums"""
        linked, written = self.link(k.eff, k.changes), [c for rid, c in k.eff if rid != 'frame']
        self.case_reads = set().union(*[self.reads(c) for c in written], *[self.reads(c) for _, c, _ in k.rejects])
        k.looks = self.case_reads
        k.blob = ' '.join(c.sexpr() for c in written) + ' '.join(c.sexpr() for _, c, _ in k.rejects)
        k.counts = any('abstract_' in p.sexpr() for _, p, _, _ in invs)              # some invariant is about a count
        return linked

    def cross(self, k, inv, ipost, isd):
        """FLL_CROSS=1: a proof is tried against small worlds in which all is added up for real"""
        if not os.environ.get('FLL_CROSS'):
            return
        self.crossed += 1
        m = self.small_case(k.start + k.after + isd + [z3.Not(ipost)] + k.accepted, sizes=(2, 3), limit=3000)
        if m is not None:
            self.s.f('error', 'X0', f'{inv["id"]} is "proved" for {k.name}, but a small case breaks it: '
                                    f'{self.cex(m, k.name, ipost)} (a fault in the checker)')

    def about_counts(self, k, inv):
        """does the question speak of a count or sum, which the proof does not add up?"""
        return 'abstract_' in k.blob + inv['blob'] or k.counts

    def induction(self, k, inv, ipost, isd, linked):
        """can this command break the invariant? First as it stands; then, when a count or sum is in it, with what the command
        does to those. (answer, the solver, {tag: rule}, a real case in a small world, were the counts needed?)"""
        real, res = None, None
        for more in ([], linked):
            sol = solver(k.start + k.after + isd + more + [z3.Not(ipost)], 30000, core=True)
            sol.set('core.minimize', not more)
            if more:                                           # often no answer comes: stop after so much work, not after so much time
                sol.set('rlimit', 6 * SECOND)
            tags = {}
            for r, c, _ in k.rejects:
                t = z3.Bool(f'acc_{r["id"]}'); tags[t] = r; sol.add(z3.Implies(t, z3.Not(c)))
            first, res = res, sol.check(*tags)
            if more and res == z3.unknown:
                res = first                                    # no proof either way: the first answer stands
            if res == z3.unsat or not self.about_counts(k, inv) or more:
                break
            if res == z3.sat and 'opaque_' not in k.blob + inv['blob']: # a count or sum: first look for a case that adds up
                real = self.small_case(k.start + k.after + isd + [z3.Not(ipost)] + k.accepted)
            if real is not None or not linked:
                break
        return res, sol, tags, real, bool(more)

    def used_rules(self, inv, sol, tags, counted):
        """the rules a proof relies on: as few as possible, and none of a lower rank than the invariant when it holds without those"""
        core = list(sol.unsat_core())
        if counted:                                            # not made small by the solver: leave them out one by one
            sol.set('rlimit', SECOND // 2)
            for t in list(core):
                rest = [u for u in core if not u.eq(t)]
                if sol.check(*rest) == z3.unsat:
                    core = rest
        used, needed = [tags[t] for t in core], self.rank.get(inv['rank'], 0)
        if any(self.rank.get(r['rank'], 0) < needed for r in used):
            sol.set('rlimit', 5 * SECOND)
            if sol.check(*[t for t, r in tags.items() if self.rank.get(r['rank'], 0) >= needed]) == z3.unsat:
                used = [tags[t] for t in sol.unsat_core()]
        return used

    def relies_on(self, k, inv, used):
        """tells a proof (P3), or that it leans on a rule of a lower rank (P4)"""
        s = self.s
        self.protected |= {r['id'] for r in used}
        low = [r for r in used if self.rank.get(r['rank'], 0) < self.rank.get(inv['rank'], 0)]
        if low:
            s.f('error', 'P4', f'{inv["id"]} ({s.rank_word(inv["rank"])}) is kept by {k.name} only thanks to lower-ranked '
                               f'{", ".join(r["id"] + " (" + s.rank_word(r["rank"]) + ")" for r in low)}: raise their rank')
        else:
            names = ', '.join(r['id'] for r in used) or 'no rule (the effects alone keep it)'
            s.f('ok', 'P3', f'{inv["id"]} is kept by {k.name} (proved; relies on {names})')

    def broken(self, k, inv, ipost, sol, real):
        """tells a case in which the invariant breaks, or that a count or an opaque function stands in the way of an answer"""
        opaque = 'opaque_' in k.blob + inv['blob']
        if real is None and (opaque or self.about_counts(k, inv)):
            if opaque:
                why = 'it depends on an opaque function or an abstracted sum/count (add a glossary fact, or keep it tested)'
            else:
                why = (('it depends on a count or sum' if 'abstract_' in k.blob + inv['blob'] else 'the spec has an invariant about a count or sum')
                       + ', and the checker found neither a proof nor a small case that breaks it (keep it tested)')
            self.s.f('warn', 'P3', f'{inv["id"]} not proved for {k.name}: {why}')
            return
        hint, case = inv['hint'] + '; ' if inv.get('hint') else '', sol.model() if real is None else real
        if self.kept_for:
            self.kept_for[1].append((k, inv, ipost, case))
        self.broke = [*self.broke, inv['id']]
        self.s.f('error', 'P3', f'{inv["id"]} can be broken by {k.name}: {hint}{self.cex(case, k.name, ipost)}')
