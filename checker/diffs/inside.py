"""One part of a term (a field, a value, a meaning) or one setting, added or taken away."""
import re
from core.hints import like, meant
from .lines import IncError, _append, _cut, _drop, _indent, norm, relations, setting_parts, strip_comment
from .terms import _checked, _set_type, field_named, spaced, term_body, term_fields, term_model, type_of, values_of
from .doc import item_text
from .increment import Op
from .shared import _apply_published, _apply_use


def _apply_inside(doc, op):
    """add or remove one part of a term (a field, a value, a meaning), or one setting; gives the operation that undoes it"""
    add = op.kind == 'add_in'
    say = f'{"add" if add else "remove"} {op.what} {op.field if op.what != "value" else op.value}'
    if op.what == 'setting':
        _setting(doc, op, add, say)
    elif op.what == 'use':
        _apply_use(doc, op, add)
    elif op.what == 'refusal':
        _refusal(doc, op, add)
    elif op.what in ('published', 'published field'):
        _apply_published(doc, op, add)
    else:
        found = doc.find(op.target)
        if not found or found[0] != 'glossary':
            raise IncError(f'{say}: {op.target} is not a term of the glossary' + like(op.target, doc.named('glossary')))
        if op.what == 'meaning':
            _meaning(doc, found[2], op, add)
        elif op.what == 'field':
            _field(found[2], op, add)
        else:
            _value(found[2], op, add, say)
    return Op('remove_in' if add else 'add_in', target=op.target, field=op.field, value=op.value, what=op.what)


def _refusal(doc, op, add):
    """`late before closed`: one reason gets its place in the order, or leaves it. A reason that another story put between the two is no
    hindrance when an `add` is taken back (op.loose)"""
    what, side, by = op.value.split()
    sec = doc.section('refusals')
    it = sec[2][0] if sec and sec[2] else None
    if not it:
        raise IncError(f'{"add to" if add else "remove from"} refusals: {op.value}: the spec has no order yet. Write the whole of it: add refusals {", ".join([what, by] if side == "before" else [by, what])}')
    now = [x.strip() for x in item_text(it).split(',')]
    say = f'{"add to" if add else "remove from"} refusals: {op.value}'
    for r in [by] if add else [by, what]:
        if r not in now:
            raise IncError(f'{say}: {r} has no place in the order' + like(r, now))
    if add and what in now:
        raise IncError(f'{say}: {what} has a place already ({", ".join(now)})')
    first, last = (what, by) if side == 'before' else (by, what)
    if not add and (now.index(last) < now.index(first) if getattr(op, 'loose', False) else now.index(last) != now.index(first) + 1):
        raise IncError(f'{say}: the order is {", ".join(now)} (written against another spec)')
    for k, line in enumerate(it['lines']):
        code = strip_comment(line)
        m = re.search(rf'(?<!\w){by if add else what}(?!\w)', code)
        if m and add:
            it['lines'][k] = line[:m.start()] + f'{first}, {last}' + line[m.end():]
            return
        if m:
            after = re.match(r'\s*,\s*', code[m.end():])
            before = re.search(r'\s*,\s*$', code[:m.start()])
            a, b = (m.start(), m.end() + after.end()) if after else (before.start(), m.end()) if before else m.span()
            if code[:a].strip() or code[b:].strip():
                it['lines'][k] = line[:a] + line[b:] if line[b:].strip() else line[:a].rstrip()
            else:                                              # it stood alone on its line
                it['lines'].pop(k)
            if not after:                                      # the last of all: no comma is left behind the one before it
                _no_comma(it)
            return


def _no_comma(it):
    for k in reversed(range(len(it['lines']))):
        code = strip_comment(it['lines'][k])
        if code.strip():
            end = len(code.rstrip())
            it['lines'][k] = code[:end].rstrip(',') + it['lines'][k][end:]
            return


def _setting(doc, op, add, say):
    sec = doc.section('settings', create=add)
    if sec and strip_comment(sec[1].split('\n')[0]).strip():
        raise IncError(f'{say}: write the settings on lines of their own, under the word `settings`')
    it = sec[2][0] if sec and sec[2] else None
    if op.value.startswith('where ') and op.field == op.value:
        _relation(sec, it, op, add, say)
        return
    parts = setting_parts(it) if it else []
    mine = next((p for p in parts if p.text.split()[0] == op.field), None)
    if add:
        if mine:
            raise IncError(f'{say}: it already exists ({norm(mine.text)})')
        if parts:
            _append(it, parts, op.value)
        elif it:
            it['lines'].insert(0, ' ' * it['indent'] + op.value)
        else:
            sec[2].append({'indent': 2, 'lines': ['  ' + op.value], 'key': 'settings'})
        return
    if not mine:
        raise IncError(f'{say}: it does not exist')
    if norm(mine.text) != op.value:
        raise IncError(f'{say}: it is "{norm(mine.text)}", not "{op.value}" (written against another spec)')
    _drop(it, parts, mine)
    if len(parts) == 1 and not relations(it):                                    # the last one: the section goes, not what stands around it
        left, at = ([] if sec[1].strip() == '' else [sec[1].strip('\n')]) + it['lines'], doc.sections.index(sec)
        if at and doc.sections[at - 1][2]:
            doc.sections[at - 1][2][-1]['lines'] += left
        else:
            doc.preamble += left
        doc.sections.pop(at)


def _relation(sec, it, op, add, say):
    """`where minimum ≤ maximum`, on a line of its own behind the settings"""
    have = relations(it) if it else []
    mine = next((i for i, r in have if r == norm(op.value)), None)
    if add and mine is not None:
        raise IncError(f'{say}: it already exists')
    if add and not it:
        raise IncError(f'{say}: this spec has no settings')
    if not add and mine is None:
        raise IncError(f'{say}: it does not exist')
    if add:
        last = max(i for i, l in enumerate(it['lines']) if strip_comment(l).strip())
        it['lines'].insert(last + 1, ' ' * it['indent'] + op.value)
    else:
        _cut(it, (mine, 0), (mine, len(strip_comment(it['lines'][mine]))))


def _meaning(doc, it, op, add):
    head, groups, meanings = term_body(it)
    lines, (text, fields, means) = it['lines'], term_model(it)
    mine = next((g for n, g in meanings if n == op.field), None)
    if add:
        if mine:
            raise IncError(f'add meaning to {op.target}: `{op.field}` already has one')
        for o in doc.section('glossary')[2]:               # the functions of all terms are one list
            if op.field.endswith('()') and o['key'] and op.field in term_model(o)[2]:
                raise IncError(f'add meaning to {op.target}: {o["key"]} already has a function {op.field}')
        at = max([head] + [i for g in groups for i in g] + [i for _, g in meanings for i in g]) + 1
        _checked(it, (text, fields, {**means, op.field: op.value}), lambda: lines.insert(at, ' ' * _indent(it) + op.value))
        return
    if not mine:
        raise IncError(f'remove meaning from {op.target}: `{op.field}` has none')
    if means[op.field] != op.value:
        raise IncError(f'remove meaning from {op.target}: it is "{means[op.field]}", not "{op.value}" (written against another spec)')
    _checked(it, (text, fields, {k: v for k, v in means.items() if k != op.field}),
             lambda: _cut(it, (mine[0], 0), (mine[-1], len(lines[mine[-1]]))))


def _field(it, op, add):
    head, parts, (text, fields, means) = term_body(it)[0], term_fields(it), term_model(it)
    mine = next((p for p in parts if p.text.split()[0] == op.field), None)
    if add:
        if mine:
            raise IncError(f'add field to {op.target}: {op.field} already exists ({norm(mine.text)})')
        _checked(it, (text, {**fields, op.field: spaced(norm(op.value.partition(' ')[2]))}, means),
                 lambda: _append(it, parts, op.value) if parts else it['lines'].insert(head + 1, ' ' * _indent(it) + op.value))
        return
    if not mine:
        raise IncError(f'remove field from {op.target}: it has no field {op.field}' + meant(op.field, fields))
    if norm(mine.text) != op.value:
        raise IncError(f'remove field from {op.target}: it is "{norm(mine.text)}", not "{op.value}" (written against another spec)')
    _checked(it, (text, {k: v for k, v in fields.items() if k != op.field}, means), lambda: _drop(it, parts, mine))


def _value(it, op, add, say):
    """one of the values that a field can have (`status open | shut`)"""
    mine = field_named(it, op.field)
    if not mine:
        raise IncError(f'{say}: {op.target} has no field {op.field}' + meant(op.field, term_model(it)[1]))
    was = type_of(mine)
    vals = values_of(was)
    if not vals:
        raise IncError(f'{say}: {op.target}.{op.field} is no list of values, it is "{was}": change it with '
                       f'`set {op.target}.{op.field} to "…", was "{was}"`')
    if add and op.value in vals[1]:
        raise IncError(f'{say}: {op.target}.{op.field} already has it')
    if not add and op.value not in vals[1]:
        raise IncError(f'{say}: {op.target}.{op.field} does not have it (it has: {", ".join(vals[1])})')
    if not add and len(vals[1]) == 2:
        raise IncError(f'{say}: {op.target}.{op.field} would keep one value only; remove the field instead')
    left = vals[1] + [op.value] if add else [v for v in vals[1] if v != op.value]
    _set_type(it, mine, vals[0] + ' | '.join(left) + vals[2])
