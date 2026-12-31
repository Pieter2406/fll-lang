"""An increment applied to a spec, and taken back. Every operation gives the one that undoes it, or refuses with an IncError."""
import re
import fllc
from core.hints import like
from .lines import IncError, _swap, conjuncts, norm, setting_parts, strip_comment
from .terms import MEANING, _set_type, definition_of, field_named, set_definition, type_of
from .doc import Doc, _set_head, fields_of, item_key, item_text, set_text
from .increment import Op
from .inside import _apply_inside


def apply(text, inc):
    """returns (new_text, undo); raises IncError when a precondition fails (the function is partial)"""
    doc = Doc(text)
    undo = []
    for op in inc.changes:
        undo.append(_apply_op(doc, op))
    return doc.text(), undo


def _apply_op(doc, op):
    """change the spec; gives the operation that undoes it"""
    if op.kind in ('add_in', 'remove_in'):
        return _apply_inside(doc, op)
    if op.kind in ('add', 'unretire'):
        (_add if op.kind == 'add' else _unretire)(doc, op)
        return Op('retire', target=op.target)
    found = doc.find(op.target)
    if not found:
        raise IncError(f'{op.kind} {op.target}: it does not exist' + like(op.target, doc.keys()))
    if op.kind == 'retire':
        return _retire(doc, op, *found)
    if op.kind == 'set':
        _set(op, found[0], found[2])
        return Op('set', target=op.target, field=op.field, new=op.old, old=op.new)
    if op.kind in ('add_part', 'remove_part'):
        _part(op, found[0], found[2])
        return Op('remove_part' if op.kind == 'add_part' else 'add_part', target=op.target, field='when', value=op.value)
    raise IncError(f'unknown operation {op.kind}')


def _add(doc, op):
    if doc.find(op.target):
        raise IncError(f'add {op.target}: it already exists')
    if op.section == 'rules':
        _add_under(doc, dict(op.item, key=op.target))
        return
    items = doc.section(op.section, create=True)[2]
    ind = items[0]['indent'] if items else 2
    it = {'indent': ind, 'key': op.target,
          'lines': [' ' * ind + l[2:] if l.startswith('  ') else l for l in op.item['lines']]}
    if op.section == 'commands':
        _add_command(doc, it, len(items))
    else:
        items.append(it)


def _unretire(doc, op):
    if doc.find(op.target):
        raise IncError(f'bring back {op.target}: it already exists')
    items = doc.section(op.section, create=True)[2]
    if op.section == 'rules':
        _add_under(doc, dict(op.item), op.pos)
    elif op.section == 'commands':
        _add_command(doc, dict(op.item), op.pos)
    else:
        items.insert(min(op.pos, len(items)), dict(op.item))


def _retire(doc, op, sec, items, it):
    pos = items.index(it)
    if sec == 'rules':
        doc.unsettle(it['block'], it)
    if sec == 'commands':                   # a command leaves with the rules that stand under it
        rs = doc.section('rules')[2]
        mine = [r for r in rs if r['block'] == it['block']]
        it = dict(it, lines=it['lines'] + [l for r in mine for l in r['lines']])
        rs[:] = [r for r in rs if r['block'] != it['block']]
        items.pop(pos)
        return Op('unretire', target=op.target, section=sec, item=it, pos=pos)
    items.remove(it)
    if sec == 'rules' and it['block'].startswith('+') and not any(r['block'] == it['block'] for r in items):
        cs = doc.section('commands')[2]                   # a block of shared rules that an increment made, now empty
        if cs and cs[-1].get('block') == it['block'] and len(cs[-1]['lines']) == 1:
            cs.pop()
    return Op('unretire', target=op.target, section=sec, item=dict(it), pos=pos)


def _place(op, sec, it):
    """(the item as one text, the value of the field that the operation names, where it starts and ends in that text)"""
    fields = fields_of(sec, it)
    if op.field not in fields:
        hint = ''
        if op.field == 'when' and 'requires' in fields:
            hint = (f': {op.target} says what must hold (`requires …`), not what is refused. Change it with '
                    f'`set {op.target}.requires to "…", was "{fields["requires"][0]}"`')
        raise IncError(f'{op.target} has no field `{op.field}` (it has: {", ".join(sorted(fields)) or "none"})' + hint)
    return item_text(it) if sec != 'glossary' else definition_of(it), *fields[op.field]


def _set(op, sec, it):
    mine = field_named(it, op.field) if sec == 'glossary' else None
    if mine and (op.field not in fields_of(sec, it) or type_of(mine) == op.old):     # the type of a field (a field may be called `definition`)
        if type_of(mine) != op.old:
            raise IncError(f'set {op.target}.{op.field}: it is "{type_of(mine)}", not "{op.old}" (written against another spec)')
        if '#' in op.new or len(fllc.split_top(f'x {op.new}')) != 1 or MEANING.match(f'{op.field} {op.new}') or not op.new:
            raise IncError(f'set {op.target}.{op.field}: "{op.new}" is not one type')
        _set_type(it, mine, op.new)
        return
    full, val, s, e = _place(op, sec, it)
    if norm(val) != op.old:
        raise IncError(f'set {op.target}.{op.field}: it is "{val}", not "{op.old}" (written against another spec)')
    if op.field == 'rank' and 'block' in it:
        _set_rank(op, it)
    elif sec == 'settings':
        _swap(it, next(p for p in setting_parts(it) if p.text.split()[0] == op.field), f'{op.field} {op.new}')
    elif sec == 'glossary':
        set_definition(it, val, op.new)
    elif sec == 'commands':
        _set_head(it, op.field, op.new)
    else:
        set_text(it, full[:s] + op.new + full[e:], val, op.new)


def _set_rank(op, it):
    """the id and rank of a rule stand between brackets at its end; `functional` is not written"""
    tag = f'[{op.target}]' if op.new == 'functional' else f'[{op.target} {op.new}]'
    for i in reversed(range(len(it['lines']))):
        code = strip_comment(it['lines'][i])
        m = re.search(r'\[' + re.escape(op.target) + r'(?: \w+)?\]\s*$', code)
        if m:
            it['lines'][i] = code[:m.start()] + tag + it['lines'][i][len(code.rstrip()):]
            break


def _part(op, sec, it):
    """one more, or one less, of the conditions between the `and`s of a rule's `when`"""
    full, val, s, e = _place(op, sec, it)
    parts = conjuncts(val)
    if op.kind == 'add_part':
        if op.value in parts:
            raise IncError(f'add to {op.target}.when: "{op.value}" is already part of it')
        new = val + ' and ' + op.value
    else:
        if op.value not in parts:
            raise IncError(f'remove from {op.target}.when: "{op.value}" is not one of its parts ({" | ".join(parts)})')
        if len(parts) == 1:
            raise IncError(f'remove from {op.target}.when: it is the only part; retire the rule instead')
        new = ' and '.join(p for p in parts if p != op.value)
    set_text(it, full[:s] + new + full[e:], val, new)


def _add_under(doc, it, pos=None):
    key = it['block']
    blk = doc.block(key, create=True)
    if blk is None:
        raise IncError(f'add {it["key"]}: "{key}" is not a command of this spec' + like(key, doc.named('commands')))
    for c in (key[1:].split(', ') if key.startswith('+') else []):
        if not doc.block(c):
            raise IncError(f'add {it["key"]}: "{c}" is not a command of this spec' + like(c, doc.named('commands')))
    rs = doc.section('rules')[2]
    mine = [r for r in rs if r['block'] == key]
    ind = mine[0]['indent'] if mine else blk['indent'] + 2
    was = len(it['lines'][0]) - len(it['lines'][0].lstrip())
    it['lines'] = [' ' * max(0, ind + len(l) - len(l.lstrip()) - was) + l.lstrip() if l.strip() else l for l in it['lines']]
    it['indent'] = ind
    rs.insert(len(rs) if pos is None else min(pos, len(rs)), it)
    doc.settle(key, it)


def _add_command(doc, it, pos):
    """a command, with the rules that were given under it"""
    cs = doc.section('commands', create=True)[2]
    tmp = Doc('commands\n' + '\n'.join(it['lines']) + '\nqueries\n')      # (a last section keeps the closing blank lines)
    head = tmp.section('commands')[2][0]
    head['key'] = it['key']
    cs.insert(min(pos, len(cs)), head)
    rs = doc.section('rules')[2]
    for r in tmp.section('rules')[2]:
        r['key'] = item_key('rules', r)
        rs.append(r)


def apply_all(text, incs):
    for inc in incs:
        text, _ = apply(text, inc)
    return text


def revert(text, inc, history=None):
    """the inverse of an increment, built from the spec it produced (a retired item comes back from the history)"""
    doc = Doc(text)
    kept = {}
    for h in history or []:
        if h.get('increment') == inc.name:
            kept = h.get('retired', {})
    undo = []
    for op in reversed(inc.changes):
        if op.kind == 'add':
            undo.append(_apply_op(doc, Op('retire', target=op.target)))
        elif op.kind == 'set':
            undo.append(_apply_op(doc, Op('set', target=op.target, field=op.field, new=op.old, old=op.new)))
        elif op.kind in ('add_in', 'remove_in'):
            undo.append(_apply_op(doc, Op('remove_in' if op.kind == 'add_in' else 'add_in', target=op.target, field=op.field,
                                          value=op.value, what=op.what)))
        elif op.kind == 'add_part':
            undo.append(_apply_op(doc, Op('remove_part', target=op.target, field='when', value=op.value)))
        elif op.kind == 'remove_part':
            undo.append(_apply_op(doc, Op('add_part', target=op.target, field='when', value=op.value)))
        elif op.kind == 'retire':
            if op.target not in kept:
                raise IncError(f'revert {inc.name}: it retired {op.target}, and no history entry keeps its old text')
            k = kept[op.target]
            undo.append(_apply_op(doc, Op('unretire', target=op.target, section=k['section'],
                                          item=dict({'indent': k['indent'], 'lines': k['lines'], 'key': op.target},
                                                    **({'block': k['block']} if 'block' in k else {})),
                                          pos=k['pos'])))
    return doc.text(), undo


def _named(inc, name):
    class N: pass
    n = N(); n.__dict__.update(inc.__dict__); n.name = name
    return n
