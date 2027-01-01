"""One spec with every toggle behind a switch: each change of a toggled story only counts while its setting `toggle_<name>` is 1 (D6)."""
import re
import fllc
from .lines import IncError, _append, conjuncts, norm, relations, setting_parts
from .doc import Doc, fields_of, item_text
from .apply import _add_under, _apply_op, apply_all
from .increment import Op
from .mixes import names_of, order, switch


class Unguardable(Exception):
    """a change that has no on/off form: another kind of field, other inputs, a word that goes. `toggle`: whose change it is"""
    def __init__(self, says, toggle=None):
        super().__init__(says)
        self.toggle = toggle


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
        raise Unguardable(f'the line {it["key"]}')
    it['lines'] = [' ' * it['indent'] + t]


def word(name):
    """the name of a toggle, as a piece of an id"""
    return re.sub(r'[^A-Za-z0-9_]', '_', name)


class Guarded:
    """the spec with its switches. A changed statement stands in it twice: as it was, while the switch is off, and as it becomes, while it is
    on. `comes` and `goes`: behind which switches a statement or command is there, or is not; the switches are written at the end, so that until
    then every statement reads as its story knows it. `copies`: {the id that people know: all ids of that statement}. `numbers`: the settings that a toggle
    changes, and the ones that stand for them while it is on"""
    def __init__(self, text, incs):
        self.doc, self.comes, self.goes, self.copies = Doc(apply_all(text, order([i for i in incs if not i.toggle]))), {}, {}, {}
        self.numbers, names, numbers = set(), names_of(incs), []
        if names:
            self.settings(', '.join(f'{switch(n)} 0' for n in names))
        for i in order([i for i in incs if i.toggle]):
            for op in i.changes:
                try:
                    if op.kind == 'set' and op.target == 'settings':
                        numbers.append((op, i.toggle))     # last: also a statement that comes later may read it
                    else:
                        self.each(op, i.toggle)
                except (IncError, Unguardable) as e:       # (IncError: it can be applied, but not to a line that has a switch in it already)
                    raise Unguardable(str(e), i.toggle)
        for op, name in numbers:
            self.number(op, name)
        used = {m for r in self.doc.section('rules')[2] for m in re.findall(r' unless (\w+)', item_text(r))}
        for key, all_ in self.copies.items():
            if len(all_) > 1 and used & set(all_):
                raise Unguardable(f'a change of {key}, to which another rule makes an exception', max(self.goes[key]))
        for key in sorted(self.comes.keys() | self.goes.keys()):
            try:
                self.write(key)
            except Unguardable as e:                       # `undone by`: a promise has no half
                raise Unguardable(str(e), max(self.comes.get(key) or self.goes[key]))
        self.text = self.doc.text()

    def settings(self, line):
        st = self.doc.section('settings', create=True)
        if st[2] and setting_parts(st[2][0]):
            _append(st[2][0], setting_parts(st[2][0]), line)
        else:
            st[2].append({'indent': 2, 'lines': ['  ' + line], 'key': 'settings'})

    def write(self, key):
        """put the switches in this statement: what it says counts only while those it comes with are on, and those it goes with are off"""
        sec, _, it = self.doc.find(key)
        for name, on in [(n, True) for n in sorted(self.comes.get(key, ()))] + [(n, False) for n in sorted(self.goes.get(key, ()))]:
            now, other = (f'{switch(name)} {"=" if on == is_now else "≠"} 1' for is_now in (True, False))
            if sec == 'commands':                          # it refuses then
                id = f'TG_{key}' if not self.doc.find(f'TG_{key}') else f'TG_{key}_{switch(name)}'
                _add_under(self.doc, {'indent': 4, 'block': key, 'key': id, 'lines': [f'    refuses {other} as toggled_off  [{id} mandatory]']})
            elif sec == 'axioms':                          # a sentence: people and the judge read it
                v, a, b = fields_of(sec, it)['text']
                t = item_text(it)
                it['lines'] = [' ' * it['indent'] + t[:a] + f'While {name} is {"on" if on else "off"}: ' + t[a:]]
            else:
                _guard(it, sec, lambda v: f'{other} or ({v})' if sec == 'invariants' else f'{now} and ({v})' if v else now)

    def copy(self, key, name):
        """a second one of this statement, behind it, for while the switch is on; the first is for while it is off"""
        sec, items, it = self.doc.find(key)
        own = next((o for o, cs in self.copies.items() if key in cs), key)
        id = f'{key}_{word(name)}'
        while self.doc.find(id):
            id += '_'
        t = item_text(it)
        t = re.sub(rf'\[{re.escape(key)}(?=[ \]])(?=[^\[]*$)', f'[{id}', t) if sec == 'rules' else re.sub(rf'^{re.escape(key)}\b', id, t)
        items.insert(items.index(it) + 1, dict(it, key=id, lines=[' ' * it['indent'] + t]))
        for marks in (self.comes, self.goes):
            if key in marks:
                marks[id] = set(marks[key])
        self.comes.setdefault(id, set()).add(name)
        self.goes.setdefault(key, set()).add(name)
        self.copies.setdefault(own, [own]).append(id)
        return id

    def number(self, op, name):
        """`set setting.most to 9, was 4`: a setting of its own for on, and each statement that reads it stands there twice"""
        st, mine = self.doc.section('settings')[2][0], re.compile(rf'(?<![\w.]){re.escape(op.field)}(?!\w)')
        rest = [l for sec, _, items in self.doc.sections if sec not in ('settings', 'rules', 'invariants', 'axioms') for it in items for l in it['lines']]
        if any(mine.search(fllc.uncomment(l)) for l in rest + [r for _, r in relations(st)]):
            raise Unguardable(f'set setting.{op.field}, which something other than a rule or a guarantee reads,', name)
        new, known = f'{op.field}_{word(name)}', self.doc.text()
        while re.search(rf'\b{new}\b', known):
            new += '_'
        self.settings(f'{new} {op.new}')
        self.numbers |= {op.field, new}
        for it in [it for sec in ('rules', 'invariants') for it in (self.doc.section(sec) or [0, 0, []])[2]]:
            key = it['key']
            if key and mine.search(item_text(it)) and name not in self.goes.get(key, ()):
                twin = it if name in self.comes.get(key, ()) else self.doc.find(self.copy(key, name))[2]
                twin['lines'] = [' ' * twin['indent'] + mine.sub(new, item_text(twin))]

    def each(self, op, name):
        """one change of a story, on every copy of its statement that is there while the switch is on"""
        for key in list(self.copies.get(op.target, [op.target])):
            if name not in self.goes.get(key, ()):
                self.guard(op, key, name)

    def guard(self, op, key, name):
        """one change, so that it only acts while its switch is on (one proof for all combinations, since fllc proves every rule for
        every setting value). Raises Unguardable for a change that has no on/off form"""
        found = self.doc.find(key)
        sec, inside = found[0] if found else '', op.kind in ('set', 'add_part', 'remove_part')
        if op.kind == 'add':
            if op.section in ('promises', 'obligations'):
                raise Unguardable(f'add {key}')            # it would hold with the switch off too
            _apply_op(self.doc, op)
            if op.section in ('rules', 'invariants', 'axioms', 'commands'):
                self.comes.setdefault(key, set()).add(name)
        elif op.kind == 'retire' and sec in ('rules', 'invariants', 'axioms', 'commands'):
            self.goes.setdefault(key, set()).add(name)
        elif inside and sec in ('rules', 'invariants', 'axioms') and name in self.comes.get(key, ()):
            _apply_op(self.doc, Op(**{**op.__dict__, 'target': key}))      # it is only there while the switch is on
        elif op.kind == 'set' and sec in ('rules', 'invariants', 'axioms'):
            _apply_op(self.doc, Op('set', target=self.copy(key, name), field=op.field, new=op.new, old=op.old))
        elif op.kind == 'remove_part' and found and not one_by_one(fields_of(sec, found[2])['when'][0]):
            _apply_op(self.doc, Op(**{**op.__dict__, 'target': self.copy(key, name)}))
        elif op.kind in ('add_part', 'remove_part'):
            _guard_part(op, found, f'{switch(name)} = 1', f'{switch(name)} ≠ 1')
        elif op.kind == 'add_in' and op.value.startswith('where '):
            raise Unguardable(f'add setting {op.value}')   # with the switch off, the settings need not keep to it
        elif op.kind == 'set' and op.field == 'definition' or op.kind == 'add_in':
            _apply_op(self.doc, op)                        # there with the switch off as well (see leaks)
        else:
            raise Unguardable(f'{op.kind.replace("_in", "")} {op.target}' + (f'.{op.field}' if getattr(op, 'field', None) else ''))


def one_by_one(cond):
    """can a part of this condition count or not, and the others stay as they are? Not beside an `or`, nor next to `some x: …`, which holds the rest"""
    depth = 0
    for w in cond.split(' '):
        depth += w.count('(') - w.count(')')
        if depth == 0 and (w == 'or' or w.endswith(':')):
            return False
    return True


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
    _guard(found[2], found[0], lambda v: ' and '.join(f'({on} or {p})' if p == op.value else p for p in parts))


def toggled_spec(text, incs):
    """one spec holding every toggle behind its switch setting"""
    return Guarded(text, incs).text
