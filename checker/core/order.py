"""Which refusal comes first when several hold (the section `refusals`): what a story changes in it, and the situations in which an app shows it."""
import itertools, re
import z3
from .effort import Solver


def turned(old, new, had, has, loose=False):
    """[(x, y, those that might be told of the two before, those that may be now)] for two reasons that a command gives in both specs, where that is not the same.
    loose: only where an app that was right is no longer sure to be"""
    for x, y in itertools.combinations(sorted(set(had) & set(has)), 2):
        then, now = old.first([x, y])[0], new.first([x, y])[0]
        if then != now and not (loose and set(then) <= set(now)):
            yield x, y, then, now


def given(spec, cmd):
    """every reason that this command gives"""
    return {r['reason'] for r in spec.rules if r['cmd'] == cmd and r['kind'] == 'reject'} | ({'forbidden'} if spec.commands[cmd]['roles'] else set())


def said(x, y, then, now):
    """in words, as same.py and story.py tell it"""
    if len(now) > 1:
        return f'it may be refused as {x} and as {y} when both hold, was always refused as {then[0]}'
    return f'refused as {now[0]} when it could be refused as {y if now[0] == x else x} as well, ' + ('before, either was right' if len(then) > 1 else f'was refused as {then[0]}')


def of_nothing(spec, reasons):
    """the ids of the refusals that need something of an input that points to a thing that is not there: its field, or what a meaning
    says of it. Such a rule does not apply (loop/CONTRACT.md), also where the rest of the situation leaves it one answer only: nobody
    owns the space of an unknown address when there are no owners at all"""
    gone = '|'.join(re.escape(r[len('unknown_'):]) for r in reasons if r.startswith('unknown_'))
    if not gone:
        return set()
    its = re.compile(rf'(?<![\w.])({gone})(\.\w| is (not )?(an? )?(?!(known|none|given|not|an?)\b)\w)|\w\([^()]*(?<![\w.])({gone})\b[^()]*\)')
    return {r['id'] for r in spec.rules if r['kind'] == 'reject' and not r.get('tmpl') and its.search(r['cond'])}


def pairs(spec, cmd):
    """[(a reason, one that comes behind it)] of this command, without those that never hold at once because one is about a thing that the other says is not there"""
    rules = {r: {x['id'] for x in spec.rules if x['cmd'] == cmd and x.get('reason') == r} for r in spec.refusals if r in given(spec, cmd)}
    return [(a, b) for a, b in itertools.combinations(rules, 2) if not any(rules[y] and rules[y] <= of_nothing(spec, [x]) for x, y in ((a, b), (b, a)))]


def first_of(ch, rejects):
    """[(a reason with a place in the order, its condition, what keeps an app from telling another one than that, {each reason behind it: its condition})]"""
    conds = {}
    absent = {r['reason']: c for r, c, _ in rejects if r['reason'].startswith('unknown_')}
    lean = {q: of_nothing(ch.s, [q]) for q in absent}
    for r, c, _ in rejects:
        gone = [z3.Not(absent[q]) for q in absent if r['id'] in lean[q]]      # an unknown room is not closed
        real = z3.And(c, *gone) if gone else c
        conds.setdefault(r['reason'], []).append(real)
    conds = {r: z3.Or(*cs) for r, cs in conds.items()}
    placed = [r for r in ch.s.refusals if r in conds]
    loose = [z3.Not(c) for r, c in conds.items() if r not in placed]
    return [(r, conds[r], loose + [z3.Not(conds[q]) for q in placed[:k]], {q: conds[q] for q in placed[k + 1:]}) for k, r in enumerate(placed)]


def goals(ch, cmd, base, ground):
    """[(name, facts)]: situations in which each reason comes first, with each of those behind it holding too in one of them, as many at once as can be"""
    out = []
    for first, holds, free, behind in first_of(ch, ch.cmd_data[cmd]['rejects']):
        while behind:
            at_once, sol = [holds, *free], Solver(5000, base)
            at_once, these = [ground(c) for c in at_once], []
            for r, c in behind.items():
                if sol.check(at_once + [ground(c)]) == z3.sat:
                    at_once.append(ground(c))
                    these.append(r)
            if not these:
                break
            out.append((f'{first} goes before {", ".join(these)}', at_once))
            behind = {r: c for r, c in behind.items() if r not in these}
    return out
