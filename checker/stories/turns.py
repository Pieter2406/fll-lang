"""The situations in which a command answers otherwise than before the story, or than a spec with a mistake in it."""
import copy
import fllc, increments, limits
from core import order
from fllc import z3
from .compare import Beside


AT_ODDS = ' (it then says two things at once)'                  # of a spec with a mistake in it


def read_as(v, was):
    """a value with `was` read into its formulas"""
    v = copy.copy(v)
    v.z = [was(z) for z in v.z] if isinstance(v.z, (tuple, list)) else was(v.z)
    v.present = None if v.present is None else was(v.present)
    return v


def aside(w, effects):
    """(what these effects say, of a second state after the command; that anyone can see a difference between the two states). Together with
    the effects of another spec they ask that each of the two specs has an outcome, and not the same one"""
    post = w.state('post')
    states = [*post['exists'].values(), *post['f'].values(), *post['inside'].values()]
    other = {f.name(): z3.Function(f'other!{f.name()}', *[f.domain(i) for i in range(f.arity())], f.range()) for f in states}
    seen = []
    for T, there in post['exists'].items():
        x, unlike = z3.Const(f'seen!{T}', there.domain(0)), [z3.BoolVal(False)]
        for (U, f), value in post['f'].items():
            if U == T:                                         # what is stored under an empty field, or in a thing that is not there, nobody sees
                filled = post['f'].get((T, f.split('.')[0] + '?'))
                unlike.append(z3.And(value(x) != other[value.name()](x), z3.BoolVal(True) if filled is None else filled(x)))
        seen.append(z3.Exists([x], z3.Or(there(x) != other[there.name()](x), z3.And(there(x), z3.Or(*unlike)))))
    swap = [(f, other[f.name()](*[z3.Var(i, f.domain(i)) for i in range(f.arity())])) for f in states]
    return [z3.substitute_funs(c, *swap) for c in effects] if swap else effects, z3.Or(z3.BoolVal(False), *seen)


def of_events(w, ours, theirs, same):
    """[(name, facts)]: when what one spec sends is not what the other one sends, both as in ch.events: (name, when it is sent, the thing it
    is sent for each of or None, [(argument, its value)], the rule). For each event: it is sent, and the two specs do not send such a one,
    with these values, the same number of times. An event that both have in the same way is left out first"""
    parts = lambda v: [*(v.z if isinstance(v.z, (tuple, list)) else [v.z])]              # a period has two
    there = lambda v: z3.BoolVal(True) if v.present is None else v.present
    some = lambda ev, fact: fact if ev[2] is None else z3.Exists([ev[2]], fact)

    def formulas(ev, x=None):
        """when it is sent, and per argument whether it has a value and which. x: for this thing"""
        put = (lambda c: c) if x is None or ev[2] is None else lambda c: z3.substitute(c, (ev[2], x))
        return put(ev[1]), [(a, put(there(v)), [put(z) for z in parts(v)]) for a, v in ev[3]]

    def alike(x, y):
        """the same words, so the same event in every situation"""
        if x[0] != y[0] or (x[2] is None) != (y[2] is None) or x[2] is not None and x[2].sort() != y[2].sort():
            return False
        (g, us), (h, vs) = formulas(x), formulas(y, x[2])
        flat = lambda args: [c for _, on, zs in args for c in (on, *zs)]
        return [a for a, *_ in us] == [a for a, *_ in vs] and len(flat(us)) == len(flat(vs)) and all(map(same, [g, *flat(us)], [h, *flat(vs)]))

    def as_often(x, events):
        """how many times these events are sent with the name and the values of x"""
        times = [z3.IntVal(0)]
        _, us = formulas(x)
        for ev in events:
            for thing in [None] if ev[2] is None else w.things(ev[2].sort()):
                h, vs = formulas(ev, thing)
                if ev[0] == x[0] and [(a, [z.sort() for z in zs]) for a, _, zs in us] == [(a, [z.sort() for z in zs]) for a, _, zs in vs]:
                    equal = [z3.And(p == q, z3.Or(z3.Not(p), z3.And(*[c == d for c, d in zip(c1, d1)]))) for (_, p, c1), (_, q, d1) in zip(us, vs)]
                    times.append(z3.If(z3.And(h, *equal), z3.IntVal(1), z3.IntVal(0)))
        return z3.Sum(*times)
    mine, others = [], list(theirs)
    for x in ours:
        twin = next((n for n, y in enumerate(others) if alike(x, y)), None)
        if twin is None:
            mine.append(x)
        else:
            del others[twin]
    return [(f'{x[0]} is sent otherwise ({x[4]})', some(x, z3.And(x[1], as_often(x, mine) != as_often(x, others)))) for x in [*mine, *others]]


def turns(text, before, every=False, slip=False):
    """goals for examples.situations: those in which a command answers otherwise than before the story. Without these a story
    could pass its tests with the old code. (Only a search: `was` in a test is worked out from the old spec by itself.)
    A question about something that both specs say in the same way has no answer: it is left out, unless `every`.
    slip: `before` is this spec with a mistake in it. Then it brings no texts of its own, and it may say two things at once: the
    situations in which it does come last, with AT_ODDS in their name"""
    made = {}

    def goals(ch, cmd):                                        # cmd None: only read the old spec
        if not made:
            old = made['old'] = Beside(fllc.Spec(before), ch, finite=ch.w.finite)
            old.mark = lambda T, rid: fllc.Checker.mark(ch, T, rid)     # another name for a new thing is no other outcome
            old.run()
        old = made['old']
        if cmd not in old.cmd_data:
            return []
        d, e = ch.cmd_data[cmd], old.cmd_data[cmd]
        # A setting with the same number in both specs is one setting, whatever number an example gives it (examples.situations). One
        # that the story gives another number has the number of the spec it stands in, on both sides
        one_of = limits.same_setting(ch.s.settings, old.s.settings)
        put = [(old.w.settings[n], ch.w.settings[one_of[n]] if n in one_of else z3.IntVal(s['default'])) for n, s in old.s.settings.items()]
        was = lambda c: z3.substitute(c, *put) if put else c
        same = lambda x, y: not every and x.eq(y)
        side = [was(c) for c in old.base() + e['sides']]
        side += [ch.w.settings[n] == s['default'] for n, s in ch.s.settings.items() if n in old.s.settings and n not in one_of]
        new = {}, {}
        for table, rejects, read in ((new[0], d['rejects'], lambda c: c), (new[1], e['rejects'], was)):
            for r, c, _ in rejects:
                table.setdefault(r['reason'], []).append(read(c))
        now, then = ({k: z3.Or(*cs) for k, cs in t.items()} for t in new)
        no = z3.BoolVal(False)
        fine, was_fine = z3.Not(z3.Or(no, *now.values())), z3.Not(z3.Or(no, *then.values()))
        eff, old_eff = [c for _, c in d['eff']], [was(c) for _, c in e['eff']]
        both = [fine, was_fine, *eff]
        one, seen = aside(old.w, old_eff)                      # the other spec has an outcome too: it does not say two things at once
        out = []                                               # (name, facts, and those that say so)
        if not same(fine, was_fine):
            out += [('accepted, was refused', [fine, z3.Not(was_fine), *eff], []), ('refused, was accepted', [z3.Not(fine), was_fine], old_eff)]
        out += [(f'{k} was not a reason, or no longer is', [z3.Xor(now.get(k, no), then.get(k, no))], [])
                for k in sorted(set(now) | set(then)) if not same(now.get(k, no), then.get(k, no))]
        out += [(f'{p} and {q} at once, and another one goes first', [now[p], now[q], then[p], then[q], *[z3.Not(c) for k, c in now.items() if k not in (p, q) and k in ch.s.first([p, q, k])[0]]], [])
                for p, q, *_ in order.turned(old.s, ch.s, then, now, loose=True)]
        if every or not {c.get_id() for c in old_eff} <= {c.get_id() for c in eff}:
            out += [('accepted, with another outcome', [*both, z3.Not(z3.And(*old_eff))], [*one, seen])]
        out += [(f'accepted, and {name}', [*both, fact], one) for name, fact in of_events(ch.w, d['events'], [
            (n, was(g), x, [(a, read_as(v, was)) for a, v in args], rid) for n, g, x, args, rid in e['events']], same)]
        # What is asked for on top, if it can be: no input points to a thing that is not there, also where that is no reason to refuse;
        # and all inputs are given
        there = [z3.Not(c) for r, c, _ in d['rejects'] if str(r.get('tmpl')).startswith('Exists')]
        real = [ch.w.state('pre')['exists'][v.T](v.z) for n, v in ch.inputs[cmd].items() if v.k == 'rec' and n != 'id' and v.T in ch.s.records]
        full = [v.present for v in ch.inputs[cmd].values() if v.present is not None]
        return [(n, side + gs + fair, there, real, full) for n, gs, fair in out] + \
            [(n + AT_ODDS, side + gs, there, real, full) for n, gs, fair in out if slip and fair]
    goals.brings = None if slip else (frozenset(fllc.check_text(before, keep=True, light=True)[1].w.texts), before)
    return goals


def alone(text, cmd):
    """the spec with this command only: it answers the same, and is read much faster. (An `undone by …` speaks of another one)"""
    doc = increments.Doc(text)
    heads, rules = doc.section('commands')[2], doc.section('rules')[2]
    rules[:] = [r for r in rules if cmd in r['block'].lstrip('+').split(', ') and not increments.says_undo(r)]
    for r in rules:
        r['block'] = cmd
    heads[:] = [h for h in heads if h['block'] == cmd]
    fllc.keep_order(doc)
    return doc.text()
