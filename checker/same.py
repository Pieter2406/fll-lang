#!/usr/bin/env python3
"""Do two versions of a spec behave the same? For tidying up a spec: merge rules, say one thing once, turn a rule around.

  python3 checker/same.py old.fll new.fll         compares two files
  python3 checker/same.py spec.fll --since main   compares the file with how it was at a commit or branch

It proves, for every situation that can come up and every value of the settings, that each command
  - is rejected in the same cases, with the same reasons;
  - makes and changes the same things, and sends the same events;
and that every guarantee of the old version (its invariants) still follows from the new one. Ids of rules, their order, how
they are split and which words of the glossary they use may all differ. What people see and call things by may not: the
commands and their inputs, the fields, the settings with their defaults, the reasons, the names of events.

The answer is one of three, and the exit code says which:
  0 the same      proved
  1 not the same  with a case that shows the difference, or: not proved (then it may still be the same)
  2 for a person  the behaviour is the same, but words that only people can judge changed (definitions, axioms, queries)

Why the proof holds: both versions start where nothing exists. If in every state that both can reach each command answers
the same and leaves the same state behind, the next state is again one that both can reach. In such a state the invariants of
both hold, because fllc proved them for each; so they may be used here. An invariant fllc only warned about is not used.
"""
import copy, functools, itertools, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, reader
from fllc import z3, Expr, SpecError
from core import ends, order, proved
from core.effort import Solver
from core.patience import spread
from core.spec import RANKS

LIMIT = 10000          # milliseconds of work per question to the solver
MAPS = 60              # ways to pair the new things of one version with those of the other that are tried


def plain(e):
    """a formula as text, in which the numbers that make bound names unique are counted from 0 (never dropped: two names
    `b` in one formula stay two names)"""
    seen = {}
    return re.sub(r'_(\d{6,}_\d+)\b', lambda m: f'_{seen.setdefault(m.group(1), len(seen))}', e.sexpr())


def squeeze(text):
    """one space for many, but not in a text between quotes"""
    return ''.join(p if n % 2 else re.sub(r'\s+', ' ', p) for n, p in enumerate(re.split(r'("[^"]*")', text))).strip()


KEPT = {}


def findings(text, path=None, without=()):
    """what fllc says about a version (kept, so that one text is checked once)"""
    key = (text, path, *sorted(without))
    if key not in KEPT:
        KEPT[key] = fllc.check_text(text, path=path, without=without, known=True).findings
    return KEPT[key]


def not_sure(found):
    """the invariants that fllc did not prove for every command"""
    return {m.split()[0].rstrip(':') for lv, c, m in found if lv in ('warn', 'error') and c in ('P0', 'P3', 'P4')}


def leaning(text, path):
    """the invariants of a version that may not be used, and what else is then not sure. Each proof of fllc uses all the
    other invariants, so one that rests on an unproved one says nothing: leave the unproved ones out and prove the rest
    again, until all that is left is proved. (None: a built-in one such as I0 is not proved: then nothing can be said.)"""
    out = set()
    while True:
        found = findings(text, path, out)
        weak = [m for lv, c, m in found if lv in ('warn', 'error') and c in ('P1', 'P7')]
        more = not_sure(found) - out
        if any('.' in i for i in more):
            return None, weak
        if not more:
            return out, weak
        out |= more


class First(fllc.Checker):
    """one version; `names` says which new thing of the other version a new thing of this one is"""
    names = {}                                    # (kind, rule) -> the name the other version gives it

    def mark(self, T, rid):
        return self.names.get((T, rid)) or super().mark(T, rid)


class Second(First):
    """the other version, read over the same things, fields, inputs and settings as the first"""
    def __init__(self, spec, first):
        super().__init__(spec, light=True)
        run = self.w.run
        self.w = copy.copy(first.w)               # shares sorts, states, settings, texts and functions
        self.w.spec, self.w.run, self.w.label = spec, run, 'b'
        self.w.totals, self.w.total_of = {}, {}   # the same words may mean something else here: see `Pair.counts`
        self.w.notes = set()


class Pair:
    must_be_sound = True                                  # else nothing can be said (story.py: then it assumes less)
    may_choose = False                                    # another order of refusals is a difference, also when the old answers are still right
    ranks_count = True                                    # another rank is a difference (not for story.py: code has no ranks)

    def apart(self, names):
        """does a formula with these names speak of something only one version has? (story.py)"""
        return False

    def __init__(self, old, new, path=None):
        self.bad, self.look, self.info = [], [], []       # differences; words for a person; good to know
        self.a, self.b = fllc.Spec(old, path), fllc.Spec(new, path)
        self.unsure, self.shaky = {}, set()               # shaky: versions of which not even the built-in promises are proved
        self.doubts = {}                                  # {what was not proved, so not leaned on: in which versions} (story.py)
        for name, text, spec in (('old', old, self.a), ('new', new, self.b)):
            found = findings(text, path)
            errors = [f'[{c}] {m}' for lv, c, m in found if lv == 'error']
            if errors:
                self.bad.append(f'the {name} version has {len(errors)} error{"s" * (len(errors) > 1)}, so nothing can be '
                                f'proved about it: {errors[0]}')
                continue
            self.unsure[name], weak = leaning(text, path)
            if not self.must_be_sound and (weak or self.unsure[name] is None):
                self.shaky.add(name)
                self.doubts.setdefault(weak[0] if weak else 'what every spec promises (a reference that points to something, a count of 0 or more)', []).append(name)
                self.unsure[name] = {i['id'] for i in spec.invariants}
                continue
            if self.unsure[name] is None:
                self.bad.append(f'not proved: in the {name} version the checker could not prove what every spec promises '
                                f'(a reference that points to something, a count of 0 or more, no circles)')
                continue
            if weak:
                self.bad.append(f'not proved: the checker is not sure that the {name} version is sound: {weak[0]}')
            if name == 'new':
                self.unproved = not_sure(found)
            for i in [i['id'] for i in spec.invariants if i['id'] in self.unsure[name]]:
                self.doubts.setdefault(i, []).append(name)

    # ---------------------------------------------------------------- what must be literally the same
    def outside(self):
        a, b = self.a, self.b
        if a.context != b.context:
            self.bad.append(f'the context is called {b.context}, was {a.context}')
        silent = lambda spec, u: not any(o['inherited'] == u for o in spec.inherited) and \
            not any(c in ('O1', 'L1') and f'uses {u},' in m for _, c, m in spec.findings)      # a context that gives words, no duties
        if [u for u in sorted(a.uses) if u in b.uses or not silent(a, u)] != [u for u in sorted(b.uses) if u in a.uses or not silent(b, u)]:
            self.bad.append(f'`uses` differs: {", ".join(a.uses) or "nothing"} | {", ".join(b.uses) or "nothing"}')
        for kind, x, y in (('command', a.commands, b.commands), ('thing', a.records, b.records)):
            for n in sorted(set(x) ^ set(y)):
                self.bad.append(f'{kind} {n} is only in the {"old" if n in x else "new"} version')
        for T in sorted(set(a.records) & set(b.records)):
            x, y = a.records[T], b.records[T]
            for f in sorted(set(x['fields']) | set(y['fields'])):
                if x['fields'].get(f) != y['fields'].get(f):
                    self.bad.append(f'field {T}.{f} is not the same in both versions')
            if x['person'] != y['person']:
                self.bad.append(f'{T} is a person in one version only')
        settings = lambda s: s.values
        x, y = settings(a), settings(b)
        for n in sorted(set(x) | set(y)):
            if squeeze(x.get(n, '')) != squeeze(y.get(n, '')):
                self.bad.append(f'setting {n} is {y.get(n, "gone")}, was {x.get(n, "not there")}')
        x, y = ({squeeze(r) for r in s.relations} for s in (a, b))
        self.bad += [f'`where {r}` is only in the {"old" if r in x else "new"} version' for r in sorted(x ^ y)]
        gives = lambda s: {n: (tuple(d['params']), squeeze(d['body'])) for n, d in s.funcs.items() if d['how'] == 'gives'}
        x, y = gives(a), gives(b)
        for n in sorted(set(x) | set(y)):
            if x.get(n) != y.get(n):
                self.bad.append(f'the glossary function {n}(…) that only has a name and types is not the same in both versions')

    def words(self):
        """the parts only people or the judge can read"""
        a, b = self.a, self.b
        for T in sorted(set(a.terms) | set(b.terms)):
            if T not in a.terms or T not in b.terms:
                if T not in a.records and T not in b.records:
                    self.look.append(f'the term {T} is {"new" if T in b.terms else "gone"}')
            elif squeeze(a.terms[T]['def']) != squeeze(b.terms[T]['def']):
                self.look.append(f'the definition of {T} changed')
        said = lambda items: sorted(f'{squeeze(x["text"])} ({x.get("kind") or ""} {x["rank"]} {" ".join(x.get("about") or [])})'
                                    for x in items)
        undone = lambda s: said([dict(u, kind=None, text=f'{u["cmd"]} {u["text"][:u["text"].rindex("[")]}') for u in s.undone])
        for kind, x, y in (('undo', undone(a), undone(b)), ('promise', said(a.promises), said(b.promises)), ('axiom', said(a.axioms), said(b.axioms)),
                           ('obligation', said(a.obligations), said(b.obligations)),
                           ('query', sorted(map(squeeze, a.queries)), sorted(map(squeeze, b.queries)))):
            for t in x:
                if t not in y:
                    self.look.append(f'{kind} gone or changed: {t[:90]}')
            for t in y:
                if t not in x:
                    self.look.append(f'{kind} new or changed: {t[:90]}')

    def definitions(self):
        """a query, promise or axiom may use a glossary phrase: then that phrase must still mean the same"""
        text = ' '.join(x['text'] for x in self.b.promises + self.b.axioms + self.b.obligations) + ' ' + ' '.join(
            self.b.queries + [t['def'] for t in self.b.terms.values()])
        low = ' ' + re.sub(r'[^\w]+', ' ', text.lower()) + ' '
        def table(s):
            out = {}
            for p, phrase, body, T in s.preds:
                out.setdefault(' '.join(phrase), []).append((((p, T),), body))
            for n, d in s.funcs.items():
                if d['how'] == 'means':
                    out.setdefault(n, []).append((tuple(d['params']), d['body']))
            return out
        x, y = table(self.a), table(self.b)
        for name in sorted(set(x) | set(y)):
            if ' ' + re.sub(r'[^\w]+', ' ', name.lower()).strip() + ' ' not in low:
                continue
            if name not in x or name not in y or len(x[name]) != len(y[name]) or \
                    not all(self.same_meaning(p, q) for p, q in zip(x[name], y[name])):
                self.look.append(f'"{name}" is used in the text of a definition, query, promise or axiom, and its meaning is not proved the same')

    def same_meaning(self, p, q):
        (ps, body), (qs, other) = p, q
        if [t for _, t in ps] != [t for _, t in qs]:
            return False
        try:
            vals = []
            for i, (_, t) in enumerate(ps):
                ft = self.a._ftype([t], t)
                sort = self.A.w.zsort(ft)
                vals.append(self.A.w.typed(ft, z3.Const(f'means_{i}_{sort}', sort)))
            def read(ck, names, text):
                env = {n: v for (n, _), v in zip(names, vals)}
                e = Expr(ck.w, env, 'pre', {})
                return e.value(reader.value(text)), e.side
            (v, s1), (u, s2) = read(self.A, ps, body), read(self.B, qs, other)
            goal = self.alike(v, u)
            return self.prove(self.B.base() + self.A.base() + s1 + s2 + self.counts(), goal) is True
        except (SpecError, z3.Z3Exception, KeyError):
            return False

    # ---------------------------------------------------------------- proofs
    def prove(self, facts, goal, hints=()):
        """True: proved. A model: a case in which it is false. None: the solver could not tell"""
        res = None
        for more in ([], list(hints)) if hints else ([],):
            s = Solver(LIMIT)
            s.add(facts); s.add(more); s.add(z3.Not(goal))
            got = s.check()
            if got == z3.unsat:
                return True
            if got == z3.sat:
                res = s.model()
        return res

    def counts(self):
        """a count or sum of one version and one of the other are the same number when every thing is worth the same in
        both, whatever the words. (Each is `the total of what every thing is worth`, so this is all there is to it.)"""
        out = []
        for d in list(self.A.w.totals.values()):
            for e in list(self.B.w.totals.values()):
                if d['T'] != e['T'] or len(d['xs']) != len(e['xs']):
                    continue
                if (d['n'], e['n']) not in self.pairs:
                    self.pairs[(d['n'], e['n'])] = self.same_total(d, e)
                order = self.pairs[(d['n'], e['n'])]
                if order is None:
                    continue
                f, g = self.A.w.total_fn(d, 'pre'), self.B.w.total_fn(e, 'pre')
                args = d['args']
                other = [args[i] for i in order]
                out.append(z3.ForAll(args, f(*args) == g(*other)) if args else f() == g())
        return out

    def same_total(self, d, e):
        """the order in which e takes the outside values of d, when each thing is worth the same in both; else None"""
        n = len(d['args'])
        if n != len(e['args']):
            return None
        try:
            p, q = self.A.w.part(d, 'pre'), self.B.w.part(e, 'pre')
        except SpecError:
            return None
        for order in itertools.islice(itertools.permutations(range(n)), 24):
            if any(d['args'][i].sort() != c.sort() for i, c in zip(order, e['args'])):
                continue
            q2 = z3.substitute(q, *zip(e['xs'] + e['args'], d['xs'] + [d['args'][i] for i in order]))
            if plain(p) == plain(q2) or self.prove(self.A.base() + self.B.base(), p == q2) is True:
                return order
        return None

    def alike(self, v, u):
        """two values (or no value, twice) are the same"""
        there = lambda x: x.present if x.present is not None else z3.BoolVal(True)
        flat = lambda x: list(x.z) if isinstance(x.z, (tuple, list)) else [x.z]
        x, y = flat(v), flat(u)
        kind = lambda k: 'rec' if k == 'person' else k          # a closed range a..b is no period [a, b)
        if kind(v.k) != kind(u.k) or len(x) != len(y) or any(p.sort() != q.sort() for p, q in zip(x, y)):
            return z3.BoolVal(False)
        return z3.And(there(v) == there(u), z3.Implies(there(v), z3.And(*[p == q for p, q in zip(x, y)])))

    def small(self, facts, goal):
        """a real case, with every count and sum added up, in which the goal is false"""
        A, B = self.A, self.B
        keep = A.w.totals
        A.w.totals = {**{('a', k): d for k, d in A.w.totals.items()}, **{('b', k): d for k, d in B.w.totals.items()}}
        try:
            return A.small_case(facts + [z3.Not(goal)], sizes=(2, 3), limit=4000)
        finally:
            A.w.totals = keep

    def ask(self, cmd, what, facts, goal, hints=()):
        """adds a difference unless the goal is proved. Returns True when it is"""
        res = self.prove(facts, goal, hints)
        if res is True:
            return True
        if res is not None and (self.A.w.totals or self.B.w.totals):       # the numbers must add up in a case we show
            res = self.small(facts, goal)
        if res is None:
            self.bad.append(f'{cmd}: not proved the same: {what} (it may still be the same)')
        else:
            there = self.prove(facts + self.known_things, goal)         # rather a case in which the things it names are there
            if isinstance(there, z3.ModelRef) and not (self.A.w.totals or self.B.w.totals):
                res = there
            elif isinstance(there, z3.ModelRef):
                res = self.small(facts + self.known_things, goal) or res
            self.bad.append(f'{cmd}: {what}: {self.case(res, cmd)}')
        return False

    def case(self, model, cmd):
        A = self.A
        A.case_reads, A.touched, A.changes = self.reads, {}, set()
        return A.cex(model, cmd).replace('counterexample with ', '')

    def run(self):
        self.outside()
        if self.bad:
            return self
        self.words()
        self.pairs = {}
        self.A = First(self.a, light=True)
        self.B = Second(self.b, self.A)
        for cmd in self.a.commands:
            self.A.prepare(cmd); self.B.prepare(cmd)
            kinds = lambda ck: [(n, {k: v for k, v in ft.items() if k not in ('src', 'fixed', 'tree', 'nonneg')},
                                 bool(ft.get('nonneg'))) for n, (ft, _) in ck.input_types[cmd].items()]
            if kinds(self.A) != kinds(self.B):
                self.bad.append(f'{cmd}: its inputs are not the same in both versions')
            self.B.inputs[cmd], self.B.input_types[cmd] = self.A.inputs[cmd], self.A.input_types[cmd]
        if self.bad:
            return self
        self.guarantees()
        for cmd in self.a.commands:
            self.command(cmd)
        self.definitions()
        return self

    def guarantees(self):
        read = lambda ck, s: [(i, *ck.invariant_expr(i, 'pre')) for i in s.invariants]
        x, y = read(self.A, self.a), read(self.B, self.b)
        built_in = [p for _, p, _, _ in self.A.ref_invariants()]
        height = {r: n for n, r in enumerate(RANKS)}
        base = self.A.base() + self.B.base() + self.counts() + [c for *_, side in x + y for c in side]
        for i, c, _ in x:
            twin = next((j for test in (lambda j, d: plain(d) == plain(c), lambda j, d: squeeze(j['text']) == squeeze(i['text']),
                                        lambda j, d: j['id'] == i['id']) for j, d, _ in y if test(j, d)), None)
            if twin and twin['rank'] != i['rank']:
                self.bad.append(f'the guarantee {i["id"]} has rank {self.b.rank_word(twin["rank"])}, was {self.a.rank_word(i["rank"])}')
                continue
            if twin and plain(next(d for j, d, _ in y if j is twin)) == plain(c):
                continue
            high = [d for j, d, _ in y if height.get(j['rank'], 0) >= height.get(i['rank'], 0)]
            if self.prove(base + built_in + high, c) is not True:
                self.bad.append(f'the guarantee {i["id"]} is gone: it does not follow from the invariants of the new version '
                                f'with the same rank or a higher one '
                                f'({squeeze(i["text"])[:80]})')
        for j, d, _ in y:
            if not any(plain(d) == plain(c) for _, c, _ in x) and self.prove(base + built_in + [c for _, c, _ in x], d) is not True:
                if j['id'] in self.unproved:
                    self.look.append(f'{j["id"]} is a new guarantee, and it is not proved')
                else:
                    self.info.append(f'{j["id"]} is a new guarantee (the old version kept it too, without saying so)')
        self.always = base + built_in + [c for i, c, _ in x if i['id'] not in self.unsure['old']] \
                                      + [d for j, d, _ in y if j['id'] not in self.unsure['new']]

    def refusals(self, ck, cmd):
        """reason -> [(rank, condition)], and the facts that come with the conditions"""
        out, facts = {}, []
        for r in ck.cmd_rules[cmd]:
            if r['kind'] == 'reject':
                c, side = ck.rule_cond(r)
                out.setdefault(r['reason'], []).append((r['rank'], c)); facts += side
        roles = ck.roles_rule(cmd)
        if roles is not None:
            out.setdefault('forbidden', []).append(('functional', roles))
        return out, facts

    def command(self, cmd):
        A, B = self.A, self.B
        before = len(self.bad)
        x, fx = self.refusals(A, cmd)
        y, fy = self.refusals(B, cmd)
        facts = [v.z >= 0 for ft, v in A.input_types[cmd].values() if ft.get('nonneg') and v.k == 'int']
        facts += [z >= 0 for ft, v in A.input_types[cmd].values() if v.k == 'period' for z in v.z]
        facts += self.always + fx + fy + A.base() + B.base() + self.counts()
        self.reads = set().union(*[A.reads(c) for _, c in sum(x.values(), [])], *[B.reads(c) for _, c in sum(y.values(), [])])
        self.known_things = [z3.Not(A.rule_cond(r)[0]) for r in A.cmd_rules[cmd] if str(r.get('tmpl')).startswith('Exists')]
        one = lambda cs: z3.Or(*[c for _, c in cs]) if cs else z3.BoolVal(False)
        for reason in sorted(set(x) | set(y)):
            p, q = x.get(reason, []), y.get(reason, [])
            if sorted(plain(c) for _, c in p) != sorted(plain(c) for _, c in q):
                if not (self.ask(cmd, f'{reason} is new for this case', facts, z3.Implies(one(q), one(p)))
                        and self.ask(cmd, f'no longer refused as {reason}', facts, z3.Implies(one(p), one(q)))):
                    continue
            ranks = lambda cs: sorted({r for r, _ in cs})
            of = lambda cs, r: [(s, c) for s, c in cs if s == r]
            if self.ranks_count and p and q and (ranks(p) != ranks(q) or len(ranks(p)) > 1 and any(
                    sorted(plain(c) for _, c in of(p, r)) != sorted(plain(c) for _, c in of(q, r))
                    and self.prove(facts, one(of(p, r)) == one(of(q, r))) is not True for r in ranks(p))):
                self.bad.append(f'{cmd}: {reason} has rank {", ".join(map(self.b.rank_word, ranks(q)))}, '
                                f'was {", ".join(map(self.a.rank_word, ranks(p)))}')
        for p, q, then, now in order.turned(self.a, self.b, x, y, self.may_choose):
            if self.prove(facts, z3.Not(z3.And(one(x[p]), one(x[q])))) is not True:
                self.bad.append(f'{cmd}: {order.said(p, q, then, now)}')
        if len(self.bad) > before:
            return                                    # what happens after "accepted" says little when that differs
        self.after(cmd, facts + [z3.Not(one(cs)) for cs in x.values()])

    def after(self, cmd, facts):
        """what an accepted command makes, changes and sends"""
        self.A.names, self.B.names = {}, {}
        self.A.effects(cmd); self.B.effects(cmd)
        first, second = (self.A, self.B) if len(self.A.news) <= len(self.B.news) else (self.B, self.A)
        swap = first is self.B
        does = lambda s: [(squeeze(r['body']), r['rank']) for r in s.rules if r['cmd'] == cmd and r['kind'] == 'does']
        old, new = does(self.a), does(self.b)
        rest = {r for r in old if r not in new} | {r for r in new if r not in old}
        if self.ranks_count and len({r for _, r in rest}) > 1:            # rules that read differently: all of one rank, else who knows which is which
            self.bad.append(f'{cmd}: the ranks of its effects are {", ".join(self.b.rank_word(r) for _, r in new)}, '
                            f'were {", ".join(self.a.rank_word(r) for _, r in old)}')
        best, tries = None, 0
        for names in self.pairings(first, second, facts):
            tries += 1
            second.names = names
            second.effects(cmd)
            found = self.effects_differ(cmd, first, second, facts, swap)
            if not found:
                second.names = {}
                return
            best = best or found
            if tries >= MAPS:
                break
        second.names = {}
        if best is None:
            self.bad.append(f'{cmd}: not proved the same: the new things it makes could not be paired (it may still be the same)')
        elif tries > 1 or len(first.news) != len(second.news):
            self.bad.append(f'{cmd}: not proved the same: {best[0]} (it may still be the same)')
        else:
            what, model = best
            if model is self.A:                       # nothing to work out: an event is gone or new
                self.bad.append(f'{cmd}: {what}'); return
            self.bad.append(f'{cmd}: not proved the same: {what} (it may still be the same)' if model is None
                            else f'{cmd}: {what}: {self.case(model, cmd)}')

    def pairings(self, first, second, facts):
        """which new thing of one version is which of the other: a command chooses a new thing freely, so both versions may
        be taken to choose the same one. Two rules of `second` may stand for one of `first` only when they never apply both."""
        names = lambda n: (n[0], n[1])
        options = []
        for n in second.news:
            fit = [m for m in first.news if m[0] == n[0] and m[2] == n[2]]
            fit.sort(key=lambda m: m[1] != n[1])
            options.append(fit)
        if any(not o for o in options):
            return
        apart = {}

        def never_both(n, m):
            key = (names(n), names(m))
            if key not in apart:
                g, h = n[3], m[3]
                if n[4] is not None:                       # one new thing per existing thing: the same one, twice
                    h = z3.substitute(h, (m[4], n[4]))
                apart[key] = n is not m and self.prove(facts, z3.Not(z3.And(g, h))) is True
            return apart[key]
        for choice in itertools.islice(itertools.product(*options), 2000):
            if all(names(p) != names(q) or never_both(n, m)
                   for (n, p), (m, q) in itertools.combinations(list(zip(second.news, choice)), 2)):
                yield {names(n): fllc.Checker.mark(first, p[0], p[1]) for n, p in zip(second.news, choice)}

    def effects_differ(self, cmd, first, second, facts, swap):
        """None, or (what differs, a case or None): the state `first` leaves behind must be one that `second` leaves behind"""
        post = second.w.state('post')
        known = facts + [c for _, c in first.facts + second.facts] + self.counts()

        def visible(T, fk, x, c):              # an old value under an empty field, or of a thing that is not there, is no behaviour
            if fk == '__exists':
                return c
            hide = [z3.Not(post['exists'][T](x))]
            f = fk.split('.')[0]
            if not fk.endswith('?') and second.s.records[T]['fields'][f].get('opt'):
                hide.append(z3.Not(post['f'][(T, f + '?')](x)))
            return z3.Or(*hide, c)
        mine = first.post_state(first.assigns)
        seen = {plain(c) for _, c in mine}
        for (_, whole), (rid, goal) in zip(second.post_state(second.assigns), second.post_state(second.assigns, visible)):
            if plain(whole) in seen or plain(goal) in seen or self.apart(second.reads(goal)):      # (the whole holds, so what one can see of it does)
                continue
            res = self.prove(known + [c for _, c in mine], goal)
            if res is not True:
                where = self.field_of(goal)
                if res is not None and (self.A.w.totals or self.B.w.totals):
                    res = self.small(known + [c for _, c in mine], goal)
                return f'afterwards {where} is not the same', res
        return self.events_differ(first, second, known, swap)

    def field_of(self, goal):
        names = self.A.reads(goal)
        for (T, fk), fn in self.A.w.state('post')['f'].items():
            if fn.name() in names and not fk.endswith('?'):
                return f'{T}.{fk}'
        for (T, fk), fn in self.A.w.state('post')['f'].items():
            if fn.name() in names:
                return f'whether {T}.{fk.rstrip("?")} is empty'
        return next((f'which {T}s there are' for T, fn in self.A.w.state('post')['exists'].items() if fn.name() in names), 'the state')

    def events_differ(self, first, second, known, swap):
        for one, other in ((first, second), (second, first)):
            for n in sorted({e[0] for e in one.events} - {e[0] for e in other.events}):
                return f'the event {n} is only sent by the {"new" if (one is first) == swap else "old"} version', self.A
        left = list(second.events)
        for ev in first.events:
            hit = next((e for e in left if self.same_event(ev, e, known)), None)
            if hit is None:
                return (f'the event {ev[0]} of the {"new" if swap else "old"} version has no event in the other that is always '
                        f'the same'), None
            left.remove(hit)
        if left:
            return f'the event {left[0][0]} is only sent by the {"old" if swap else "new"} version', None
        return None

    def same_event(self, p, q, known):
        (n, g, x, args, _), (m, h, y, brgs, _) = p, q
        if n != m or (x is None) != (y is None) or [a for a, _ in args] != [b for b, _ in brgs]:
            return False
        if x is not None and x.sort() != y.sort():
            return False
        same = z3.And(*[self.alike(v, u) for (_, v), (_, u) in zip(args, brgs)])
        if x is not None:                                   # sent for each of many things: for one and the same thing
            one = z3.Const('sent_for', x.sort())
            g, h = z3.substitute(g, (x, one)), z3.substitute(h, (y, one))
            same = z3.substitute(same, (x, one), (y, one))
        return self.prove(known, z3.And(g == h, z3.Implies(g, same))) is True


def compare(old, new, path=None):
    """(code, lines): 0 the same, 1 not the same or not proved, 2 a person must read some words"""
    try:
        p = Pair(old, new, path).run()
    except (SpecError, z3.Z3Exception) as e:
        return 1, [f'not proved: {e}']
    lines = [f'✗ {t}' for t in p.bad] + [f'! {t}' for t in p.look] + [f'· {t}' for t in p.info]
    return (1 if p.bad else 2 if p.look else 0), lines


def main():
    proved.use()
    args = sys.argv[1:]
    if odd := [a for a in args if a.startswith('-') and a != '--since']:
        ends.cannot(f'same does not know {", ".join(odd)}')
    try:
        if '--since' in args:
            k = args.index('--since')
            rev = args[k + 1]
            del args[k:k + 2]
            path = args[0]
            here = os.path.dirname(os.path.abspath(path))
            got = subprocess.run(['git', 'show', f'{rev}:./{os.path.basename(path)}'], cwd=here, capture_output=True, text=True)
            if got.returncode:
                ends.cannot(f'cannot read {path} at {rev}: {got.stderr.strip()}')
            old, new, names = got.stdout, fllc.read_spec(path), f'{path} at {rev} and now'
        else:
            old, new, path = fllc.read_spec(args[0]), fllc.read_spec(args[1]), args[1]
            names = f'{args[0]} and {args[1]}'
        old = fllc.link(old, path)
    except IndexError:
        ends.usage(__doc__)
    except (OSError, UnicodeDecodeError, SpecError) as e:
        ends.stop(e)
    if old != new:                                    # fllc on both versions at the same time
        try:
            KEPT.update(zip([(old, path), (new, path)], spread('checking both versions', functools.partial(findings, path=path), [old, new])))
        except (SpecError, z3.Z3Exception):
            pass                                      # said by `compare`
    code, lines = compare(old, new, path)
    print(f'same: {names}')
    for t in lines:
        print('  ' + t)
    print('  = ' + ('the same behaviour, proved' if code == 0 else 'NOT proved the same' if code == 1 else
                    'the same behaviour, proved; a person must read the words above'))
    sys.exit(1 if code else 0)


if __name__ == '__main__':
    main()
