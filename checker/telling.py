"""The change between two versions of a spec, told as the lines of a story: somebody changes a copy of the spec, and this writes the story.
This is `fll new ONE.fli app.fll "title" --from app.next.fll` (F48)."""
import collections, difflib, re
import grammar
from answers import HEAD, block
from diffs.lines import IncError, _words, norm, relations, setting_parts, strip_comment
from diffs.terms import term_model, values_of
from diffs.apply import apply
from diffs.increment import Increment
from diffs.doc import Doc, ID_SECTIONS, fields_of, item_text

ADDS = {'invariants': 'invariant', 'promises': 'promise', 'axioms': 'axiom', 'obligations': 'obligation', 'queries': 'query', 'glossary': 'term', 'commands': 'command'}

PERSON = re.compile(r'[^:]* is +a +Person *:')


def says(text):
    """what a spec says, without order, layout or an empty section"""
    out = Doc(text).canonical()
    out['commands'] = {k: v for k, v in out.get('commands', {}).items() if not k.startswith('+')}      # each shared rule knows its commands itself
    return {k: v for k, v in out.items() if v and v != {'_head': ''}}


def changes_told(old, new):
    """[line] of the story that makes the spec `new` of the spec `old`. Raises IncError with what no story can say"""
    a, b = Doc(old), Doc(new)
    _twice(a, b)
    if says(old) == says(new):
        raise IncError('the two say the same, so there is no story in it (remarks and layout are no change)')
    for s in a.sections + b.sections:                          # a line that nobody can point at can't be taken away or changed
        for it in s[2]:
            if s[0] not in ('uses', 'publishes') and not it['key']:
                raise IncError(f'this line has no name or number, so no story can point at it: {item_text(it)}')
    if _head(a, 'context') != _head(b, 'context'):
        raise IncError('a story cannot give a spec another name (`context`)')
    gone, rest = _rules(a, b)
    lists = list(_lists(a, b))                                 # a word is no longer given away before it goes, and is given away after it came
    return [*(x for x in lists if x.startswith('remove')), *_terms(a, b), *(x for x in lists if not x.startswith('remove')), *_settings(a, b), *_order(a, b), *_commands(a, b, gone), *rest, *_named(a, b)]


def _twice(a, b):
    """a name or number that is taken: one of the two would be left out, so the copy is mended first"""
    for name in dict.fromkeys(s[0] for s in b.sections):
        def keys(doc):
            its = [it for s in doc.sections if s[0] == name for it in s[2]]
            return [p.text.split()[0] for it in its for p in setting_parts(it)] if name == 'settings' else [it['key'] for it in its if it['key'] and not it['key'].startswith('+')]
        if name not in ('uses', 'publishes') and (two := [k for k, n in collections.Counter(keys(b)).items() if n > max(1, keys(a).count(k))]):
            raise IncError(f'{two[0]} stands twice, under `{"commands" if name == "rules" else name}`. Give the new one a name or number of its own, or take one of the two out')
        if name not in ('uses', 'publishes', 'rules') and sum(s[0] == name for s in b.sections) > 1:
            raise IncError(f'`{name}` stands on two places. Put them together under one heading, in the spec and in this copy; that changes nothing that it says')


def _answers(old, new):
    """[the answers that only `new` has]. A story adds answers, and no more"""
    was, now = ({n: norm(said) for n, said in block(t)} for t in (old, new))
    free = max([*was, *now], default=0) + 1
    if two := [n for n, k in collections.Counter(n for n, _ in block(new)).items() if k > 1 and n not in was]:
        raise IncError(f'Q{two[0]} stands twice in `# Answers`. Give one of them a number of its own: the next free number is Q{free}')
    for n in was:
        if n not in now:
            raise IncError(f'Q{n} is gone from the copy, and a story takes no answer away. Put it back; is it no longer true, then add the new question below it, as Q{free}')
        if now[n] != was[n]:
            raise IncError(f'Q{n} is another answer in the copy than in the spec, and a story only adds answers. Put the old one back, and write yours below it: the next free number is Q{free}')
    return [(n, said) for n, said in block(new) if n not in was]


def _head(doc, name):
    sec = doc.section(name)
    return norm(strip_comment((sec[1] or '').split('\n')[0])) if sec else ''


def _items(doc, name):
    sec = doc.section(name)
    return {it['key']: it for it in sec[2]} if sec else {}


def _added(what, it, add='add '):
    """an item with its lines below it, as it stands behind `add`; the blank lines and remarks that close it are about what follows"""
    lines = list(it['lines'])
    while len(lines) > 1 and not strip_comment(lines[-1]).strip():
        lines.pop()
    pad = len(lines[0]) - len(lines[0].lstrip())
    return [f'{add}{what} '.lstrip() + lines[0].strip()] + [l[pad:] if l[:pad].strip() == '' else l.lstrip() for l in lines[1:]]


def _set(target, field, now, was):
    q = lambda s: f'"{s}"' if field != 'rank' else s
    return f'set {target}.{field} to {q(now)}, was {q(was)}'


def _lists(a, b):
    """what it takes from other specs, and what it gives them"""
    def words(doc, name):
        all_ = []
        for sec in (s for s in doc.sections if s[0] == name):
            got, wrong = _words(doc, sec)
            if got is None:
                raise IncError(f'`{name}` cannot be read: {wrong}')
            all_ += got.items() if isinstance(got, dict) else got
        return all_
    was, now = ({f'{n}: {w}' if w else n for n, ws in words(d, 'uses') for w in (ws or [''])} for d in (a, b))
    yield from (f'remove use of {x}' for x in sorted(was - now))
    yield from (f'add use of {x}' for x in sorted(now - was))
    was, now = (dict(words(d, 'publishes')) for d in (a, b))
    for w in [*was, *(w for w in now if w not in was)]:
        if w not in now:
            yield f'remove published {w}({", ".join(was[w])})'
        elif w not in was:
            yield f'add published {w}({", ".join(now[w])})'
        else:
            yield from (f'add published field to {w}: {f}' for f in now[w] if f not in was[w])
            yield from (f'remove published field from {w}: {f}' for f in was[w] if f not in now[w])


def _terms(a, b):
    was, now = _items(a, 'glossary'), _items(b, 'glossary')
    yield from (f'retire {T}' for T in was if T not in now)
    for T, it in now.items():
        if T not in was:
            yield from _added('term', it)
            continue
        (said, fields, means), (said2, fields2, means2) = term_model(was[T]), term_model(it)
        if bool(PERSON.match(said)) != bool(PERSON.match(said2)):        # no story makes a person of a thing: the word goes, and comes back
            yield f'retire {T}'
            yield from _added('term', it)
            continue
        before, after = (fields_of('glossary', x).get('definition', ('',))[0] for x in (was[T], it))
        if norm(before) != norm(after):
            yield _set(T, 'definition', norm(after), norm(before))
        yield from (f'remove meaning from {T}: {means[m]}' for m in means if means2.get(m) != means[m])
        yield from (f'remove field from {T}: {f} {fields[f]}' for f in fields if f not in fields2)
        for f, t in fields2.items():
            if f not in fields:
                yield f'add field to {T}: {f} {t}'
            elif t != fields[f]:
                yield from _type(T, f, fields[f], t)
        yield from (f'add meaning to {T}: {means2[m]}' for m in means2 if means2[m] != means.get(m))


def _type(T, f, was, now):
    """one more value in a list of values, or else another type"""
    x, y = values_of(was), values_of(now)
    if x and y and (x[0], x[2]) == (y[0], y[2]) and set(x[1]) & set(y[1]) and len(set(x[1]) & set(y[1])) > 1:
        yield from (f'add value to {T}.{f}: {v}' for v in y[1] if v not in x[1])
        yield from (f'remove value from {T}.{f}: {v}' for v in x[1] if v not in y[1])
    elif not (x and y and (x[0], sorted(x[1]), x[2]) == (y[0], sorted(y[1]), y[2])):
        yield _set(T, f, now, was)


def _settings(a, b):
    def all_(doc):
        it = _items(doc, 'settings').get('settings')
        return ({p.text.split()[0]: norm(p.text) for p in setting_parts(it)}, [r for _, r in relations(it)]) if it else ({}, [])
    (was, rel), (now, rel2) = all_(a), all_(b)
    yield from (f'remove setting {r}' for r in rel if r not in rel2)
    yield from (f'remove setting {was[n]}' for n in was if n not in now)
    for n, t in now.items():
        if n not in was:
            yield f'add setting {t}'
        elif t != was[n]:
            yield f'set setting.{n} to {t.partition(" ")[2]}, was {was[n].partition(" ")[2]}'
    yield from (f'add setting {r}' for r in rel2 if r not in rel)


def _order(a, b):
    """the refusals: each that comes, goes or moves, by the one that it stands beside"""
    was, now = ([x.strip() for x in item_text(d['refusals']).split(',')] if d else [] for d in (_items(a, 'refusals'), _items(b, 'refusals')))
    if was == now:
        return
    if not was or not now:
        yield f'add refusals {", ".join(now)}' if now else 'retire refusals'
        return
    keep = [was[i + k] for i, _, n in difflib.SequenceMatcher(None, was, now, False).get_matching_blocks() for k in range(n)]
    if not keep:
        yield _set('refusals', 'order', ', '.join(now), ', '.join(was))
        return
    at = list(was)
    for r in [r for r in was if r not in keep]:
        i = at.index(r)
        yield f'remove from refusals: {r} before {at[i + 1]}' if i + 1 < len(at) else f'remove from refusals: {r} after {at[i - 1]}'
        at.pop(i)
    first = now.index(keep[0])
    yield from (f'add to refusals: {now[i]} before {now[i + 1]}' for i in reversed(range(first)))
    yield from (f'add to refusals: {r} after {now[i]}' for i, r in enumerate(now[1:]) if i >= first and r not in keep)


def _commands(a, b, gone):
    """gone: the rules that leave their place. They go first: a new command may bring one of them"""
    was, now = _items(a, 'commands'), _items(b, 'commands')
    yield from (f'retire {c}' for c in was if c not in now and not c.startswith('+'))
    yield from gone
    for c, it in now.items():
        if c.startswith('+'):                                  # the line of the rules that some commands share: it comes with the first of these
            continue
        if c not in was:
            yield from _added('command', it)
            yield from ('  ' + l for r in b.section('rules')[2] if r['block'] == c for l in _added('', r, ''))
            continue
        x, y = fields_of('commands', was[c]), fields_of('commands', it)
        yield from (_set(c, f, norm(y[f][0]), norm(x[f][0])) for f in ('inputs', 'by') if norm(x[f][0]) != norm(y[f][0]))


def _rules(a, b):
    """([the rules that leave their place], [what is added to a command that was there, or changed])"""
    was, now = _items(a, 'rules'), _items(b, 'rules')
    old, new = _items(a, 'commands'), _items(b, 'commands')
    stays = lambda it: it['block'].startswith('+') or it['block'] in new      # a rule goes with its command, and is not named then
    gone, out = [f'retire {r}' for r, it in was.items() if r not in now and stays(it)], []
    for r, it in now.items():
        if r in was and was[r]['block'] == it['block'] and (said := _fields(r, 'rules', was[r], it)) is not None:
            out += said
            continue
        if r in was and stays(was[r]):
            gone.append(f'retire {r}')
        if it['block'] in old or it['block'].startswith('+'):
            out += _added(f'rule to {it["block"].lstrip("+")}:', it)
    return gone, out


def _fields(key, section, was, now):
    """what is otherwise in one statement, field by field; None when it is another kind of statement now"""
    x, y = fields_of(section, was), fields_of(section, now)
    if item_text(was) == item_text(now):
        return []
    if not x or x.keys() != y.keys():
        return None
    out = [_set(key, f, norm(y[f][0]), norm(x[f][0])) for f in y if norm(x[f][0]) != norm(y[f][0])]
    return out if all(w for w, *_ in y.values()) else None


def _named(a, b):
    for name in [n for n in ID_SECTIONS if n != 'rules'] + ['queries']:
        was, now = _items(a, name), _items(b, name)
        yield from (f'retire {k}' for k in was if k not in now)
        for k, it in now.items():
            said = _fields(k, name, was[k], it) if k in was else None
            if said is None:
                yield from [f'retire {k}'] * (k in was) + _added(ADDS[name], it)
            else:
                yield from said


def story(id, title, old, new, base, file='the spec'):
    """the whole story that makes `new` of `old`, with the answers that only `new` has. It is applied here first: what it does not say after all is an IncError"""
    asked = [f'  #   Q{n} {said}' for n, said in _answers(old, new)]
    if asked and says(old) == says(new):
        raise IncError(f'only answers are new, and a story is about what changes: type {"it" if len(asked) == 1 else "them"} in {file} itself')
    lines = changes_told(old, new)
    text = '\n'.join([f'increment {id} for story "{title}", based on {base}', *('  ' + l for l in lines), *(['', '  # Answers', *asked] if asked else [])]) + '\n'
    try:
        got, _ = apply(old, Increment(text, id, grammar.several(old) + grammar.several(new)))
    except IncError as e:
        raise IncError(f'a part of this change cannot be told as a story, so nothing was written: {e}')
    x, y = says(got), says(new)
    if left := sorted(k for k in {**x, **y} if x.get(k) != y.get(k)):
        x, y = (d.get(left[0]) or {} for d in (x, y))
        what = sorted(k for k in {**x, **y} if x.get(k) != y.get(k)) if isinstance(x, dict) and isinstance(y, dict) else []
        raise IncError(f'a part of this change cannot be told as a story, so nothing was written. It stands under `{"commands" if left[0] == "rules" else left[0]}`' + (f': {what[0]}' if what else ''))
    return text


def remarks(old, new, said):
    """the remarks that somebody wrote in `new`, and that the story does not take along"""
    def notes(text):
        out, inside = [], False                                # the block of answers goes along by itself
        for raw in text.split('\n'):
            m = raw[len(strip_comment(raw)):].strip()
            inside = bool(HEAD.match(raw)) or inside and raw.lstrip().startswith('#') and bool(raw.strip(' #'))
            if m and not inside:
                out.append(m)
        return out
    have = notes(old) + notes(said)
    return [n for n in dict.fromkeys(notes(new)) if n not in have]
