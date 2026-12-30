"""Increments behind a toggle: one spec with every toggle behind a switch, and the proof for every combination (D6)."""
import itertools, re
import fllc
from .lines import IncError, _append, conjuncts, norm, setting_parts
from .doc import Doc, fields_of, item_text
from .apply import _add_under, _apply_op, apply_all
from .commuting import parts_between
from .independence import check_text_raw


def switch(name):
    return 'toggle_' + re.sub(r'\W', '_', name)


class Unguardable(Exception):
    pass


def _guard(it, sec, make):
    """write the condition of a rule or invariant anew: make(condition, or None when a rule has none) gives the new one"""
    f, t = fields_of(sec, it), item_text(it)
    if 'requires' in f:                                   # as what it refuses, so that the switch can stand in it
        need, g = f['requires'][0], f.get('if')
        cond = f'({g[0]}) and not ({need})' if g else f'not ({need})'
        m = re.match(r'requires\s+.*?(\s+unless \w+)?\s+else (\w+)(\s*\[.*\])$', t)
        t = f'refuses {make(cond)}{m.group(1) or ""} as {m.group(2)}{m.group(3)}'
    elif 'then' in f:
        v, a, b = f['then']
        g = fllc.split_when(v)
        t = t[:a] + (f'when {make(g[0])}, {g[1]}' if g else f'when {make(None)}, {v}') + t[b:]
    elif 'when' in f:
        v, a, b = f['when']
        t = t[:a] + make(v) + t[b:]
    elif sec == 'invariants':
        v, a, b = f['text']
        t = t[:a] + make(v) + t[b:]
    else:
        raise Unguardable(f'{it["key"]} has no condition to guard')
    it['lines'] = [' ' * it['indent'] + t]


def guard_ops(doc, inc):
    """apply a toggled increment so that it only acts when its switch setting is 1 (D6: one proof for all
    combinations, since fllc proves every rule for every setting value). Raises Unguardable for a change that
    has no on/off form (a rank or reason, a retired word or command)."""
    on, off = f'{switch(inc.toggle)} = 1', f'{switch(inc.toggle)} ≠ 1'

    def only(it, sec, now, other):
        """what this rule or invariant says counts only while the switch is `now`"""
        _guard(it, sec, lambda v: f'{other} or ({v})' if sec == 'invariants' else f'{now} and ({v})' if v else now)
    for op in inc.changes:
        found = doc.find(op.target)
        if op.kind == 'add':
            _apply_op(doc, op)
            sec, _, it = doc.find(op.target)
            if sec in ('rules', 'invariants'):
                only(it, sec, on, off)
            elif sec == 'commands':
                _add_under(doc, {'indent': 4, 'block': op.target, 'key': f'TG_{op.target}',
                                 'lines': [f'    refuses {off} as toggled_off  [TG_{op.target}]']})
        elif op.kind == 'retire':
            if not found or found[0] not in ('rules', 'invariants'):
                raise Unguardable(f'retire {op.target}')
            only(found[2], found[0], off, on)
        elif op.kind == 'set' and op.target == 'settings':
            _apply_op(doc, op)                             # proofs hold for every setting value anyway
        elif op.kind == 'set' and op.field == 'when' and (found or [''])[0] != 'glossary':
            if not found:
                raise IncError(f'set {op.target}.when: it does not exist')
            if norm(fields_of(found[0], found[2])['when'][0]) != op.old:
                raise IncError(f'set {op.target}.when: it is not "{op.old}"')
            _guard(found[2], found[0], lambda v: f'({on} and ({op.new})) or ({off} and ({v}))')
        elif op.kind in ('add_part', 'remove_part'):
            _guard_part(op, found, on, off)
        elif op.kind == 'add_in' and op.value.startswith('where '):
            raise Unguardable(f'add setting {op.value}')      # with the switch off, the settings need not keep to it
        elif op.kind == 'set' and op.field == 'definition' or op.kind == 'add_in':
            _apply_op(doc, op)                             # there with the switch off as well (see leaks)
        else:
            raise Unguardable(f'{op.kind} {op.target}.{getattr(op, "field", "")}')


def _guard_part(op, found, on, off):
    """one of the conditions between the `and`s of a `when` counts only with the switch on (add), or off (remove)"""
    if not found:
        raise IncError(f'{op.target}: it does not exist')
    parts = conjuncts(fields_of(found[0], found[2])['when'][0])
    if op.kind == 'add_part':
        _guard(found[2], found[0], lambda v: f'{v} and ({off} or {op.value})')
        return
    if op.value not in parts:
        raise IncError(f'remove from {op.target}.when: "{op.value}" is not one of its parts')
    rest = ' and '.join(p for p in parts if p != op.value)
    _guard(found[2], found[0], lambda v: f'{rest} and ({on} or {op.value})')


def toggled_spec(text, incs):
    """one spec holding every toggle behind its switch setting"""
    names = sorted({i.toggle for i in incs if i.toggle})
    doc = Doc(apply_all(text, order([i for i in incs if not i.toggle])))
    st = doc.section('settings', create=True)
    line = ', '.join(f'{switch(n)} 0' for n in names)
    if st[2] and setting_parts(st[2][0]):
        _append(st[2][0], setting_parts(st[2][0]), line)
    else:
        st[2].append({'indent': 2, 'lines': ['  ' + line], 'key': 'settings'})
    for i in order([i for i in incs if i.toggle]):
        guard_ops(doc, i)
    return doc.text()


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
    """D6: every combination in ONE fllc run (one Z3 proof per check, for every value of every switch)"""
    t = toggled_spec(text, incs)
    spec, fs = check_text_raw(t, path)
    bad = leaks(text, incs, path) + [f'[{c}] {m[:140]}' for lv, c, m in sorted(fs) if lv == 'error']
    return t, sum(1 for f in fs if f[0] == 'ok'), bad


def toggles(text, incs, path=None):
    """every combination of toggles is checked (D6). Increments without a toggle are always on."""
    names = sorted({i.toggle for i in incs if i.toggle})
    always = [i for i in incs if not i.toggle]
    errs = check_closure(incs)
    results = []
    for bits in itertools.product([False, True], repeat=len(names)):
        on = {n for n, b in zip(names, bits) if b}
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


def check_closure(incs):
    """a toggle holds every increment that depends on one of its increments"""
    by = {i.name: i for i in incs}
    errs = []
    for i in incs:
        for d in i.depends:
            if d in by and by[d].toggle and i.toggle != by[d].toggle:
                errs.append(f'{i.name} depends on {d} (toggle {by[d].toggle}) but is not in that toggle')
    return errs


def order(incs):
    """dependency order (a linked group is applied as one increment, D4)"""
    by, out, seen = {i.name: i for i in incs}, [], set()
    def visit(i, path=()):
        if i.name in seen:
            return
        if i.name in path:
            raise IncError(f'dependency cycle: {" -> ".join(path + (i.name,))}')
        for d in i.depends:
            if d in by:
                visit(by[d], path + (i.name,))
        seen.add(i.name); out.append(i)
    for i in incs:
        visit(i)
    return out
