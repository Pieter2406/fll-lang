"""Does what a story says stand in the spec already? For a story that was applied before, also when no history tells it."""
import functools, os
from .apply import _apply_op, _place
from .doc import Doc
from .history import history_path, stored
from .lines import IncError, norm
from .terms import field_named, type_of

SAME, THERE, GONE, NOT = 'in these words', 'in other words', 'gone, or never there', 'not there'
only_read = functools.lru_cache(8)(Doc)                         # the specs that many stories are held against: never changed here


def op_stands(text, op):
    """how one change of a story stands in this spec"""
    found = only_read(text).find(op.target)
    if op.kind == 'retire':
        return NOT if found else GONE
    if not found:
        return GONE if op.kind in ('remove_in', 'remove_part') else NOT
    if op.kind == 'add':
        words = lambda it: norm(' '.join(it['lines']))
        return SAME if words(found[2]) == words(op.item) else THERE
    if op.kind == 'set':
        try:
            mine = field_named(found[2], op.field) if found[0] == 'glossary' else None
            now = type_of(mine) if mine else norm(_place(op, found[0], found[2])[1])
        except IncError:                                       # it has no such part any more
            return THERE
        return SAME if now == op.new else NOT if now == op.old else THERE
    try:                                                       # one value, field or condition more, or one less
        _apply_op(Doc(text), op)
        return NOT
    except IncError as e:
        if op.kind in ('remove_in', 'remove_part'):
            return GONE
        said = str(e)
        return SAME if said.endswith((f'already exists ({op.value})', 'it already exists', 'already has it', 'is already part of it')) else THERE


def by_words(text, inc):
    """how the spec has all that this story brings: SAME, in the words of the story; THERE, some of it in other words: a later story changed that, or this one was
    never applied and another brought the rest; NOT, something is not there, or nobody can tell. That something is gone proves nothing by itself"""
    how = {op_stands(text, op) for op in inc.changes}
    return NOT if NOT in how or SAME not in how else THERE if THERE in how else SAME


def stands(text, inc, path):
    """is this story in the spec? The history tells it, or else the words"""
    try:
        h = stored(history_path(path))
        with open(inc.path, encoding='utf-8') as f:
            story = f.read().split()
    except (IncError, OSError, AttributeError):                # said by who checks the history
        h, story = [], []
    inside = False
    for x in h:
        if x['increment'] == inc.name:
            inside = (x.get('source') or '').split() in ([], story)          # another story may have its name
        elif x['increment'] == f'revert {inc.name}':
            inside = False
    return inside and (not inc.base or inc.base in {x['before'] for x in h}) or by_words(text, inc) == SAME


def already(inc, path):
    """what to say of a story that is in the spec when somebody looks at it as if it were not"""
    return f'{inc.name} is in {os.path.basename(path)} already: what it brings stands there. Something else to change? That is a story of its own: fll new NEXT.fli {path}'
