"""Switching a toggle while the app is in use: what was made until then was not made for the other side of the switch.

The proofs say that every command keeps the guarantees of the mix that it runs in. Switching itself is no command: a guarantee that
only counts with the toggle on says nothing of the things that were made while it was off, and one that the toggle takes away comes
back over the things that were made without it. So for every guarantee that a toggle brings or takes, the solver looks for data that
is right before the switch and wrong after it. Where it finds none, or the guarantee held all along, nothing is said."""
import re
import z3
import fllc
from core.proofs import solver
from .doc import Doc, item_text
from .mixes import names_of, switch


def bare(text):
    """an invariant without the switches around it"""
    while m := re.match(r'(.*?)toggle_\w+ [=≠] 1 or \((.*)\)\s*$', text, re.S):
        text = m.group(1) + m.group(2)
    return text


def held_all_along(guarded, id, path):
    """does every command keep this guarantee, whatever is on?"""
    doc = Doc(guarded)
    it = doc.find(id)[2]
    it['lines'] = [' ' * it['indent'] + bare(item_text(it))]
    try:
        found = fllc.check_text(doc.text(), path=path, light=False).findings
    except fllc.SpecError:
        return False
    return not any(lv in ('error', 'warn') and c in ('P0', 'P3') and re.match(rf'{re.escape(id)}\b', m) for lv, c, m in found)


def to_put_right(incs, guarded, ch, path=None, numbers=()):
    """[(the toggle, 'on' or 'off', what to do first)] for a spec with its switches of which every mix is proved. numbers: the settings that a
    toggle changes, and their new ones; these have the values of the spec here, for whether data must be put right hangs on them"""
    out, kept = [], {}
    for n in names_of(incs):
        mine = [o for i in incs if i.toggle == n for o in i.changes]
        made = {o.target for o in mine if o.kind == 'add' and o.section == 'glossary'}
        out += [(n, 'on', f'every {o.target} made before has no {o.field}: give it one') for o in mine
                if o.kind == 'add_in' and o.what == 'field' and o.target not in made and not re.match(rf'{re.escape(o.field)} optional\b', o.value)]
    invs = ch.ref_invariants() + ch.invariants()
    facts = [p for _, p, _, _ in invs] + [x for *_, sd in invs for x in sd]
    facts += [ch.w.settings[n] == ch.s.settings[n]['default'] for n in numbers]
    for inv, now, _, _ in invs:
        for n in names_of(incs):
            sw = ch.w.settings[switch(n)]
            if not re.search(rf'\b{switch(n)}\b', inv.get('text', '')):
                continue
            for to in (1, 0):
                before = [z3.substitute(f, (sw, z3.IntVal(1 - to))) for f in ch.base() + facts]
                if solver(before + [z3.Not(z3.substitute(now, (sw, z3.IntVal(to))))], 10000).check() == z3.unsat:
                    continue
                id = inv['id']
                if id not in kept:
                    kept[id] = held_all_along(guarded, id, path)
                if not kept[id]:
                    says = bare(inv['text']).strip()
                    out.append((n, 'on' if to else 'off', f'what is there may not keep to {id} ({says}), because nothing asked for it until then: put that right'))
    return sorted(set(out), key=lambda x: (x[0], x[1] == 'off', x[2]))
