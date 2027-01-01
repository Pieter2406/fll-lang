"""Limits on how many there may be: `count of (open Proposal v: …) ≥ max_open`, where `max_open` is 4.

An example holds a few things of each kind (examples.SIZE), so it never reaches such a limit, and code that forgets it passes. But a
spec holds for every number that a setting can have (so the proofs say, core/facts.py), and a product reads its settings
(../loop/CONTRACT.md). So an example may give the setting a lower number. A limit on a sum (`sum of i.price over …`) counts as one
too. A number that is written in the rule itself (`≥ 4`) is what it is, and no example reaches it.
"""
import z3

COMPARES = {z3.Z3_OP_LE, z3.Z3_OP_LT, z3.Z3_OP_GE, z3.Z3_OP_GT, z3.Z3_OP_EQ, z3.Z3_OP_DISTINCT}


def compared(formulas):
    """the names of the settings that are held against a count or a sum somewhere in these formulas of a small world. There a count is
    written out as one `If(it is counted, 1, 0)` for each thing: a number that is 0 for what is not counted"""
    parts, out = {}, set()                                 # of a formula: the settings in it, and whether it holds a count

    def look(e):
        if e.get_id() in parts:
            return parts[e.get_id()][1:]
        kids = [e.body()] if z3.is_quantifier(e) else e.children()
        got = [look(k) for k in kids]
        names = frozenset().union(*[n for n, _ in got])
        counts = any(c for _, c in got)
        if z3.is_const(e) and e.decl().name().startswith('set!'):
            names = frozenset({e.decl().name()[len('set!'):]})
        elif z3.is_app_of(e, z3.Z3_OP_ITE) and z3.is_int(e) and z3.is_int_value(kids[2]) and kids[2].as_long() == 0:
            counts = True
        elif z3.is_bool(e):
            if counts and z3.is_app(e) and e.decl().kind() in COMPARES and z3.is_int(kids[0]):
                out.update(names)
            names, counts = frozenset(), False                 # what decides whether a thing is counted is not held against the count
        parts[e.get_id()] = (e, names, counts)             # e is kept: Z3 gives a number again once its formula is gone
        return names, counts
    for f in formulas:
        look(f)
    return out


def lowered(w, settings, formulas, size):
    """(what a small world may say of its settings, what it says when the limits have their own numbers, one by one). A setting that is a
    limit on how many may be lower than it is: 1 up to `size`, the number of things of a kind. Also a limit of 2 or 3, for the thing that
    a command is about is one of the three and often does not count itself. The switch of a toggle (`fll toggles -o`) may be on or off. Every
    other setting has its own number"""
    limits = {n for n in compared(formulas) if n in settings and settings[n]['default'] > 1}
    own = {n: w.settings[n] == d['default'] for n, d in settings.items()}
    low = {n: z3.And(1 <= w.settings[n], w.settings[n] <= min(size, settings[n]['default'])) for n in settings if n in limits}
    low.update({n: z3.And(0 <= w.settings[n], w.settings[n] <= 1) for n, d in settings.items() if n.startswith('toggle_') and d['default'] in (0, 1)})
    return [z3.Or(own[n], low[n]) if n in low else own[n] for n in own], [own[n] for n in own if n in low]


def same_setting(new, old):
    """{name in the old spec: name in the new spec} of every setting that has the same number in both, also when only its name is another
    one now: then the old name is gone, the new one was not there, and an example that gives it a lower number gives that to both"""
    left = [n for n in new if n not in old]
    out = {}
    for m, d in old.items():
        n = m if m in new else next((n for n in left if new[n] == d), None)
        if n is not None and new[n] == d:
            out[m] = n
            left = [x for x in left if x != n]
    return out
