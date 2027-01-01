"""Increments behind a toggle, and the proof for every combination of on and off (D6)."""
import copy, json, os, re
import z3
import fllc
from core.proofs import solver
from .lines import IncError
from .apply import apply_all
from .commuting import parts_between
from .guarding import Guarded, Unguardable, toggled_spec                       # noqa: F401
from .doc import Doc, spec_hash
from .history import history_path, stored
from .independence import check_text_raw
from .mixes import Alive, cannot_exist, check_closure, mistakes, mixes, names_of, order, smallest, switch, told
from .switching import to_put_right

UNPROVED = ('P0', 'P1', 'P2', 'P3', 'P6', 'P7', 'P8')     # a warning with one of these: a proof that was not found
MOST = 5                                              # toggles with a change that has no on/off form: 32 runs


def leaks(text, incs, path=None):
    """what an increment outside a toggle uses of one inside it: gone when the switch is off, and the one proof does not see that"""
    out = []
    for i in incs:
        for j in incs:
            if i.toggle and j is not i and j.toggle != i.toggle:
                try:
                    around = apply_all(text, order([x for x in incs if not x.toggle and x is not j]))
                except IncError:
                    around = text
                out += [f'{j.name} needs {x}, which {i.name} adds behind the toggle {i.toggle}' for x in parts_between(around, i, j, path)[0]]
    return out


def toggles_at_once(text, incs, path=None):
    """(the spec with its switches, how many proofs, what is wrong)"""
    r = prove_all(text, incs, path)
    return r.text, r.proved, [f'{told(on)}: {short(b)}' if on is not None else short(b) for on, b in r.bad]


def short(says):
    """a finding on one line, with only the start of its counterexample"""
    return says if len(says) <= 145 or 'counterexample' not in says else says[:145]


class Result:
    """text: the spec with its switches (None: there is none). proved: how many proofs. bad: [(the toggles that are on, or None, what is
    wrong)]. unsure: what was not decided. first: [(toggle, on or off, what to put right before)]. apart: {toggle: its change that has no on/off form}.
    open: how many of `unsure` may be a mistake in a mix (the others are advice)"""
    def __init__(self, text=None, proved=0, bad=(), unsure=(), first=(), apart=(), open=0):
        self.open = open
        self.text, self.proved, self.bad, self.unsure, self.first, self.apart = text, proved, list(bad), list(unsure), list(first), dict(apart)


def prove_all(text, incs, path=None):
    """D6: every combination in ONE fllc run (one Z3 proof per check, for every value of every switch), then what that run cannot
    see, mix by mix (mixes.py). A toggle with a change that has no on/off form is really applied or left out: two runs"""
    bad = mistakes(text, incs)
    if bad:
        return Result(bad=[(None, b) for b in bad])
    bad = [(on, b) for on, bs in cannot_exist(text, incs, path) for b in bs] + [(None, b) for b in leaks(text, incs, path)]
    if bad:
        return Result(bad=bad)
    apart, specs = behind_switches(text, incs)
    found, unsure, proved, first = [], [], [], []
    for on, chosen, spec in specs:
        r = one_run(spec, chosen, path)
        found += [(on if b_on is None and on else b_on if b_on is None else b_on | on, [b]) for b_on, b in r.bad]
        unsure += [f'{told(on)}: {u}' if on else u for u in r.unsure]
        first += r.first
        proved.append(r.proved)
    unsure, old = sort_out(list(dict.fromkeys(unsure)), text, incs, path)
    open_ = len(unsure)
    if old:
        unsure.append(f'{old} thing{"s are" if old > 1 else " is"} not proved without these stories either: `fll check` names {"them" if old > 1 else "it"}')
    unsure += [f'{i.name} was written on another version of this spec: look whether it still says what you want, and then put `based on {spec_hash(text)}` in it'
               for i in incs if i.base and i.base != spec_hash(text)]
    names = {i.name for i in incs}
    unsure += [f'{i.name} depends on {d}, which is not among these stories: is it applied already?'
               for i in incs for d in i.depends if d not in names | applied(path)]
    unsure += [f'what is there when {n} is switched: “{apart[n]}” was tried by really applying it and by leaving it out, and not by switching. So look at the data yourself' for n in sorted(apart)]
    found = once(found)
    found = once([(o, [b]) for on, b in found for o in (in_which(b, text, incs, path) if on is None else [on])])
    return Result(specs[0][2].text if not apart else None, min(proved), found, sorted(set(unsure), key=unsure.index), sorted(set(first), key=first.index), apart, open_)


def sort_out(unsure, text, incs, path):
    """(what is news, how many are not): the spec had the same proof missing already, and no story touches what it is about"""
    changes, doc = [o for i in incs for o in i.changes], Doc(text)
    where = {o.target: doc.find(o.target) for o in changes}
    far = any(o.kind in ('set', 'retire', 'add_part', 'remove_part') and (not where[o.target] or where[o.target][0] != 'rules') for o in changes)     # other proofs lean on it
    if not unsure or far:
        return unsure, 0
    near = {w for o in changes for w in [o.target, *re.findall(r'\w+', str((where[o.target] or [0, 0, {}])[2].get('block') or getattr(o, 'item', {}).get('block') or ''))]}
    before = {f'[{c}] {m}' for lv, c, m in check_text_raw(text, path)[1] if lv == 'warn'}
    news = [u for u in unsure if u not in before or near & set(re.findall(r'\w+', u))]
    return news, len(unsure) - len(news)


def behind_switches(text, incs):
    """({toggle: its change that has no on/off form}, [(which of these are on, the stories, their spec with switches)]): one spec when there are none.
    A story that is really applied can itself take the on/off form from another, by an exception to the rule that this one changes"""
    apart = {}
    while True:
        specs = []
        try:
            for on in mixes(sorted(apart)):
                chosen = [i for i in incs if i.toggle not in apart] + [off_the_switch(i) for i in incs if i.toggle in on]
                specs.append((on, chosen, Guarded(text, chosen)))
            return apart, specs
        except Unguardable as e:
            if e.toggle is None or e.toggle in apart:      # this would go round for ever
                raise IncError(f'{e} cannot stand behind a switch, and no toggle is to blame: tell the makers of FLL')
            apart[e.toggle] = str(e)
        if len(apart) > MOST:
            raise IncError(f'{len(apart)} toggles have a change that cannot stand behind a switch ({"; ".join(f"{n}: {apart[n]}" for n in sorted(apart))}): '
                           f'that is too many to try every mix. Finish some of them first: apply their stories, or drop them')


def in_which(says, text, incs, path):
    """the mixes with the fewest toggles that make this mistake: each is checked by itself, the smallest first, and at most 16 of them"""
    head = lambda b: b.partition('counterexample')[0]
    for on in sorted(mixes(names_of(incs)), key=len)[:16] if names_of(incs) else ():
        chosen = [i for i in incs if not i.toggle or i.toggle in on]
        _, fs = check_text_raw(apply_all(text, order(chosen)), path)
        if any(lv == 'error' and head(f'[{c}] {m}') == head(says) for lv, c, m in fs):
            return [on]
    return [None]


def once(found):
    """each mistake once, with the fewest toggles; what is wrong in every mix needs none"""
    known = [(on, bs) for on, bs in found if on is not None]
    plain = [b for on, bs in found if on is None for b in bs]
    return [(None, b) for b in dict.fromkeys(plain)] + [(on, b) for on, bs in smallest([(o, [b for b in bs if b not in plain]) for o, bs in known]) for b in bs]


def off_the_switch(inc):
    """a story behind a toggle that is on, as a story without one"""
    new = copy.copy(inc)
    new.toggle, new.toggles = None, []
    return new


def one_run(g, incs, path):
    """the one proof for every value of the switches, and what it cannot see"""
    try:
        spec, ch = fllc.check_text(g.text, keep=True, path=path)
    except fllc.SpecError as e:
        return Result(g.text, bad=[(None, f'[READ] {e}')])
    fs = sorted(set(spec.findings))
    say = lambda m: whose(m, g)
    dead, open_ = Alive(incs, ch, g).dead()
    bad = [(on, f'[{c}] {say(m)}') for lv, c, m in fs if lv == 'error' for on in breaks(incs, ch, c, m)] + [(on, say(b)) for on, bs in dead for b in bs]
    unsure = [f'[{c}] {say(m)}' for lv, c, m in fs if lv == 'warn' and c in UNPROVED] + [f'{told(on)}: {say(b)}' for on, b in open_]
    return Result(g.text, sum(1 for f in fs if f[0] == 'ok'), bad, unsure, [] if bad else to_put_right(incs, g.text, ch, path, g.numbers))


def breaks(incs, ch, code, msg):
    """the mixes with the fewest toggles in which a guarantee is broken; [None]: that is not known here"""
    m = re.match(r'(\S+) can be broken by (\w+)', msg) if code == 'P3' else None
    if not m or not names_of(incs):
        return [None]
    d, sw = ch.cmd_data[m.group(2)], {n: ch.w.settings[switch(n)] for n in names_of(incs)}
    post, side = next((post, side) for inv, _, post, side in ch.ref_invariants() + ch.invariants() if inv['id'] == m.group(1))
    facts = ch.base() + d['inv_pre'] + d['sides'] + [z3.Not(c) for _, c, _ in d['rejects']] + [c for _, c in d['eff']] + side + [z3.Not(post)]
    text = ' '.join(f.sexpr() for f in facts)
    names = [n for n in sw if re.search(rf'\b{switch(n)}\b', ' '.join(f.sexpr() for f in facts[len(ch.base()):]))]
    if 'abstract_' in text or len(names) > 6:                   # a count: only the proof itself adds it up
        return [None]
    sol, out = solver(facts, 10000), []
    for on in sorted(mixes(names), key=len):
        if not any(o <= on for o in out) and sol.check([sw[n] == int(n in on) for n in names]) != z3.unsat:
            out.append(on)
    return out or [None]


def whose(msg, g):
    """a copy of a changed statement is told by the id that people know, and a switch is 1 or 0"""
    for id, copies in g.copies.items():
        for c in copies[1:]:
            msg = re.sub(rf'\b{re.escape(c)}\b', id, msg)
    return re.sub(r'\b(toggle_\w+) (?!1\b)\d+', r'\1 0', msg)     # every other number is off


def applied(path):
    """the stories that the history next to the spec has"""
    hp = history_path(path) if path else ''
    return {h['increment'] for h in stored(hp)}


def toggles(text, incs, path=None):
    """every combination of toggles is checked (D6). Increments without a toggle are always on."""
    names = names_of(incs)
    always = [i for i in incs if not i.toggle]
    errs = check_closure(incs)
    results = []
    for on in mixes(names):
        chosen = always + [i for i in incs if i.toggle in on]
        try:
            t = apply_all(text, order(chosen))
        except IncError as e:
            results.append((on, None, [f'does not apply: {e}']))
            continue
        spec, fs = check_text_raw(t, path)
        bad = [f'[{c}] {m[:120]}' for lv, c, m in sorted(fs) if lv == 'error']
        results.append((on, sum(1 for f in fs if f[0] == 'ok'), bad))
    return names, errs, results
