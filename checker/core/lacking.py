"""The statement that is missing: a guarantee may be true and yet not proved, because the proof starts from a situation that can never
come about and nothing in the spec says so. `every open Loan l: l.tool.state is out` is such a statement.

It is looked for among the short ones: one thing (or two of a kind), perhaps only in one state, and what one or two of its fields say, or those of
a thing it points to. Only what is false in the case that was found can help. One is given only when two things are proved: with it the action
keeps the guarantee, and every action keeps the statement. Then the case can never come about, for a life starts with nothing there.
"""
import re
import z3
from reader import SpecError
from core.patience import over, tell
from core.effort import SECOND
from core.proofs import solver

TRIES, CASES = 4000, 600                                       # so many statements are read, and so many asked of the solver


def paths(s, T, x, deep=True):
    """[(how it is written, its type)] of the fields of x and of the things that these point to, and what the glossary says of such a thing in a word"""
    yield from ((f'{x} is {m["word"]}', {'k': 'word'}) for m in s.says if 'word' in m and m['term'] == T and not s.records[T].get('from'))
    for f, ft in s.records[T]['fields'].items():
        if s.records[T].get('from') and not ft.get('fixed'):   # its own spec can change that at any moment
            continue
        yield f'{x}.{f}', ft
        if deep and ft['k'] == 'ref' and not ft.get('opt') and ft['T'] in s.records:
            yield from paths(s, ft['T'], f'{x}.{f}', False)


def through(s, T, x):
    """[(field, claims)]: what must be so of a thing that an optional field points to, when there is one"""
    for f, ft in s.records[T]['fields'].items():
        if ft['k'] == 'ref' and ft.get('opt') and ft['T'] in s.records:
            there = list(paths(s, ft['T'], f'{x}.{f}', False))
            yield f'{x}.{f}', [yes for p, gt in there for yes, _ in says(p, gt)]


def says(path, ft):
    """[(what it says, how the opposite is written)] of one field alone, the shorter ones first"""
    if ft.get('opt'):
        yield f'{path} is none', f'{path} is not none'
        yield f'{path} is not none', f'{path} is none'
    elif ft['k'] == 'enum':
        for v in ft['vals']:
            yield f'{path} is {v}', f'{path} is not {v}'
        for v in ft['vals'] if len(ft['vals']) > 2 else ():
            yield f'{path} is not {v}', f'{path} is {v}'
    elif ft['k'] in ('bool', 'word'):
        yield path, f'not {path}'
        yield f'not {path}', path


def compares(s, there):
    """what two fields, or a field and a setting, say of each other"""
    plain = [(p, ft) for p, ft in there if not ft.get('opt')]
    for i, (p, ft) in enumerate(plain):
        alike = [q for q, gt in plain if q != p and gt.get('word') == ft.get('word') and gt['k'] == ft['k'] and gt.get('T') == ft.get('T')]
        if ft['k'] == 'int':
            yield from (f'{p} ≤ {q}' for q in alike)
            if ft['word'] in ('count', 'number', 'percent'):
                yield from (f'{p} {sign} {n}' for n in s.settings for sign in '≤≥')
                yield f'{p} ≥ 1'
        elif ft['k'] in ('ref', 'text'):
            yield from (f'{p} = {q}' for q in alike if q > p)


def candidates(s, kinds):
    """statements about these kinds of things, the short ones of every kind first"""
    for form in (alone, sometimes, two):
        for T in kinds:
            yield from form(s, T, T[0].lower())


def alone(s, T, x):
    """what one thing always says, and in one state"""
    claims = claimed(s, T, x)
    yield from (f'every {T} {x}: {c}' for c in claims)
    yield from (f'every {w} {T} {x}: {c}' for w in states(s, T) for c in claims if not c.startswith(f'{x}.status '))


def sometimes(s, T, x):
    """what it says when one of its own fields says something, or of the thing that it may point to"""
    about, claims = lambda c: c.split(' is ')[0].replace('not ', ''), claimed(s, T, x)
    for p, ft in paths(s, T, x, False):
        for yes, no in says(p, ft) if not (states(s, T) and p == f'{x}.status') else ():
            if ' is not ' not in yes or ft.get('opt'):
                yield from (f'every {T} {x}: {no} or {c}' for c in claims if about(c) != about(yes))
    yield from (f'every {T} {x}: {p} is none or {c}' for p, claims in through(s, T, x) for c in claims)


def two(s, T, _):
    """no two of them share something"""
    words = [m['word'] for m in s.says if 'word' in m and m['term'] == T]
    for f, ft in s.records[T]['fields'].items():
        if ft['k'] in ('ref', 'text') and not ft.get('opt'):
            yield from (f'no two {w}{T} a, b: a.{f} = b.{f}' for w in ['', *(w + ' ' for w in states(s, T))])
            yield from (f'no two {T} a, b: a.{f} = b.{f} and a is {w} and b is {w}' for w in words)


def states(s, T):
    return s.records[T]['fields'].get('status', {}).get('vals') or ()


def claimed(s, T, x):
    there = list(paths(s, T, x))
    return [yes for p, ft in there for yes, _ in says(p, ft)] + list(compares(s, there))


class Lacking:
    def __init__(self, ch):
        self.ch, self.s, self.found = ch, ch.s, {}
        self.known = {i['text'] for i in ch.s.invariants}
        self.made = {T for d in ch.assigned.values() for T, f in d if f == '__exists'}      # of what no action makes nobody knows how it is

    def look(self):
        """{(guarantee, command): {'line', 'rank', 'raise', 'never'}} of the guarantees that an action breaks"""
        s, breaks = self.s, self.ch.kept_for[1]
        for n, (k, inv, ipost, model) in enumerate(breaks):
            tell('looking for a statement that is missing', n + 1, len(breaks))
            for text, formulas in [(g['text'], g['formulas']) for g in self.found.values()]:       # one may do for several
                if self.false_in(model, formulas[0]) and self.helps(k, ipost, formulas):
                    break
            else:
                text, formulas = self.first(k, inv, ipost, model)
            if text:
                self.found[inv['id'], k.name] = {'text': text, 'formulas': formulas, 'k': k, 'inv': inv, 'ipost': ipost}
        others = any((level == 'error' or level == 'warn' and code in ('P0', 'P1', 'P3', 'P7')) and (m := re.match(r'(\S+) can be broken by (\w+)', msg) or 1)
                     and (m == 1 or (m[1], m[2]) not in self.found) for level, code, msg in s.findings)
        ids, out, heavy = {}, {}, {}
        for g in self.found.values():                          # one line for several guarantees weighs as much as the heaviest
            ids.setdefault(g['text'], self.free_id(len(ids)))
            heavy[g['text']] = max(heavy.get(g['text'], 'technical'), g['inv']['rank'], key=lambda r: self.ch.rank.get(r, 0))
        for key, g in self.found.items():
            g['rank'] = heavy[g['text']]
            rank = 'integrity' if g['rank'] == 'invariant' else s.rank_word(g['rank'])
            g = out[key] = {'line': f'{ids[g["text"]]} {rank} {g["text"]}', 'rank': rank, 'raise': self.too_light(g), 'never': not others}
            s.f('info', 'G9', f'{key[0]} with {key[1]}: ' + ('this case can never come about, and ' if g['never'] else '') + f'with one more invariant it is proved: {g["line"]}'
                + (f'; raise {", ".join(g["raise"])} to {rank}' if g['raise'] else ''))
        return out

    def free_id(self, more):
        s = self.s
        taken = {r['id'] for r in s.rules + s.undone + s.invariants + s.promises + s.axioms}
        n = 1 + max([int(m[1]) for i in s.invariants if (m := re.fullmatch(r'I(\d+)', i['id']))], default=0)
        while f'I{n}' in taken or more:
            more -= f'I{n}' not in taken
            n += 1
        return f'I{n}'

    def first(self, k, inv, ipost, model):
        """(the first statement with which it is proved, its formulas), or (None, None)"""
        s = self.s
        looks = inv['reads'] | k.looks
        near = [T for T in s.records if not s.records[T].get('from') and T in self.made and self.ch.w.state('pre')['exists'][T].name() in looks]
        near.sort(key=lambda T: not re.search(rf'\b{T}\b', inv['text']))                # what the guarantee itself speaks of comes first
        asked = 0
        for n, text in enumerate(candidates(s, near)):
            if n > TRIES or asked > CASES or over():
                break
            if text in self.known:
                continue
            try:
                pre, ps = self.ch.invariant_expr({'text': text}, 'pre')
                post, qs = self.ch.invariant_expr({'text': text}, 'post')
            except (SpecError, z3.Z3Exception):
                continue
            if ps or qs or not self.false_in(model, pre):
                continue
            asked += 1
            if self.helps(k, ipost, (pre, post)) and self.stays((pre, post)):
                return text, (pre, post)
        return None, None

    def false_in(self, model, pre):
        """is the statement false in the case that was found? One that is true there leaves the case as it is"""
        if not (z3.is_quantifier(pre) and pre.is_forall()):
            return False
        n = pre.num_vars()
        todo = [[]]
        for i in range(n):
            todo = [xs + [x] for xs in todo for x in model.get_universe(pre.var_sort(i)) or []]
        return any(z3.is_false(model.eval(z3.substitute_vars(pre.body(), *reversed(xs)), True)) for xs in todo[:200])

    def ask(self, k, facts, goal):
        sol = solver(k.start + k.accepted + k.after + facts + [z3.Not(goal)], 20000)
        sol.set('rlimit', SECOND)
        return sol.check() == z3.unsat

    def helps(self, k, ipost, formulas):
        return self.ask(k, [formulas[0]], ipost)

    def stays(self, formulas):
        """does every action keep it?"""
        pre, post = formulas
        looks = self.ch.reads(post)
        return all(self.ask(k, [pre], post) for k in self.ch.kept_for[0].values() if looks & k.changes)

    def too_light(self, g):
        """the rules of a lower rank that the two lean on: with these the checker would ask for a higher one (P4)"""
        ch, (pre, post), out = self.ch, g['formulas'], set()
        need = ch.rank.get(g['rank'], 0)
        looks = ch.reads(post)
        for k, goal in [(g['k'], g['ipost'])] + [(k, post) for k in ch.kept_for[0].values() if looks & k.changes]:
            sol, tags = solver(k.start + k.after + [pre, z3.Not(goal)], 20000, core=True), {}
            sol.set('core.minimize', True)
            for r, c, _ in k.rejects:
                t = z3.Bool(f'acc_{r["id"]}')
                tags[t] = r
                sol.add(z3.Implies(t, z3.Not(c)))
            if sol.check(*tags) == z3.unsat:
                out |= {r['id'] for r in ch.used_rules({'rank': g['rank']}, sol, tags, False) if ch.rank.get(r['rank'], 0) < need}
        return sorted(out)
