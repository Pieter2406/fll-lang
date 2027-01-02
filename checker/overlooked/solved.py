"""A case that no sample hit: how a command of the story is let through, how a new refusal comes about, and where the command does something else than before.
The samples (single.py) are dealt by chance, so a narrow case such as "once more, for at most 10 % more than was approved" comes up in none of them. The solver finds it."""
import z3
import examples
from core import patience
from stories.turns import alone, turns
from fllc import SpecError


def goals(g, cmd, through, whens, refusals, otherwise):
    """for examples.situations: what has to hold in the cases that are still missing, with the numbers of the spec itself"""
    before = alone(g.a.text, cmd) if otherwise else None
    other = turns(alone(g.b.text, cmd), before) if before else None

    def first(ch, _):
        rejects, effects = ch.cmd_data[cmd]['rejects'], [c for _, c in ch.cmd_data[cmd]['eff']]
        real = [ch.w.settings[n] == s['default'] for n, s in ch.s.settings.items()]
        day, types = ch.w.now / 1440, ch.input_types[cmd]
        near = [[v.z > day - 1000, v.z < day + 1000] for n, v in ch.inputs[cmd].items() if types.get(n, ({},))[0].get('word') == 'date']      # so that it reads as `60 days ago`
        fine = [z3.Not(c) for _, c, _ in rejects] + effects + real
        out = [('let through', fine, *near)] if through else []
        for r in ch.cmd_rules[cmd]:         # with each of its `when …`, and without
            if r['id'] in whens:
                guard = ch.does_guard(r)[0]
                out += [(f'with {r["id"]}', [guard] + fine, *near), (f'without {r["id"]}', [z3.Not(guard)] + fine, *near)]
        for reason in refusals:
            out += [(reason, [c] + [z3.Not(c2) for r2, c2, _ in rejects if r2['reason'] != reason] + real, *near) for r, c, _ in rejects if r['reason'] == reason]
        return out + [(name, facts + real, *wishes) for name, facts, *wishes in (other(ch, cmd) if other else [])]
    first.brings = other.brings if other else ''               # the texts that the old spec looks at
    return first


def cases(g, cmd, through, whens, refusals, otherwise):
    """the situations that the solver finds for these, one for each; nothing when it finds none or the time is up"""
    if patience.over() or not (through or whens or refusals or otherwise):
        return
    try:
        for _, _, P in examples.situations(alone(g.b.text, cmd), only={cmd}, first=goals(g, cmd, through, whens, refusals, otherwise), rest=False):
            yield P
    except (SpecError, z3.Z3Exception):                        # it cannot be written down for the solver: then no case is shown, as before
        return
