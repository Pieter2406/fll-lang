"""The sections `uses` and `publishes`: what a spec takes from other contexts, and what it gives them."""
import re
import fllc
from core.hints import like, meant
from .lines import IncError, _empty, _entry, _lines, _put, _raw, _split, _words, strip_comment
from .terms import term_model


def _blanks(doc, sec):
    """the blank lines that close the section before this one: a section that comes or goes takes them along"""
    at = doc.sections.index(sec)
    prev = next((s for s in reversed(doc.sections[:at]) if s[1] is not None), None)
    lines = prev[2][-1]['lines'] if prev and prev[2] else prev[1].split('\n') if prev else []
    out = []
    while len(lines) > 1 and not lines[-1].strip():
        out.insert(0, lines.pop())
    if prev and not prev[2]:
        prev[1] = '\n'.join(lines)
    return out


def _unblank(doc, sec, lines):
    """and gives them back"""
    at = doc.sections.index(sec)
    prev = next((s for s in reversed(doc.sections[:at]) if s[1] is not None), None)
    if prev and prev[2]:
        prev[2][-1]['lines'] += lines
    elif prev:
        prev[1] = '\n'.join(prev[1].split('\n') + lines)


def _tail(sec):
    """the lines without words that close a section (blank lines, comments on lines of their own)"""
    lines = sec[2][-1]['lines'] if sec[2] else sec[1].split('\n')
    out = []
    while len(lines) > 1 and not strip_comment(lines[-1]).strip():
        out.insert(0, lines.pop())
    if not sec[2]:
        sec[1] = '\n'.join(lines)
    return out


def _section_for(doc, name):
    """the section, made when it is not there: it stands before the blank lines that closed the one before it"""
    sec = doc.section(name)
    if sec is None:
        sec = doc.section(name, create=True)
        sec[1] = '\n'.join([''] + _blanks(doc, sec))
    return sec


def _gone_when_empty(doc, sec):
    if _empty(sec):
        note = _split(sec[1].split('\n')[0])[2].strip()     # a comment behind the section's word stays, as a line
        left = ([note] if note else []) + [l for l in sec[1].split('\n')[1:]] \
            + [l for it in sec[2] for l in it['lines'] if not strip_comment(l).strip()]
        _unblank(doc, sec, left)
        doc.sections.remove(sec)


def _new_line(sec, text):
    """one more line at the end of a section, before the lines without words that close it"""
    tail = _tail(sec)
    ind = sec[2][0]['indent'] if sec[2] else 2
    sec[2].append({'indent': ind, 'lines': [' ' * ind + text] + tail, 'key': None})


def _drop_line(sec, holder, i):
    """a line that says nothing any more goes; a comma that led to it goes with it"""
    if isinstance(holder, list):                            # the line of the section's word stays, with its comment
        note = _split(_raw(holder, i))[2].strip()
        _put(holder, i, note and '   ' + note)
        return
    at = _lines(sec).index((holder, i))
    lines = _lines(sec)
    before = next((x for x in reversed(lines[:at]) if _split(_raw(*x))[1]), None)
    if before is not None and _split(_raw(*before))[1].endswith(',') and not _split(_raw(holder, i))[1].endswith(','):
        pre, code, note = _split(_raw(*before))             # the list ended here: it ends one line earlier now
        _put(*before, pre + code[:-1].rstrip() + note)
    pre, _, note = _split(_raw(holder, i))
    if note.strip():                                        # the comment that stood behind it stays, on a line of its own
        holder['lines'][i] = pre + note.strip()
    else:
        del holder['lines'][i]
    if not holder['lines'] or not any(strip_comment(l).strip() for l in holder['lines']):
        k = sec[2].index(holder)
        rest = holder['lines']
        sec[2].pop(k)
        if k and rest:
            sec[2][k - 1]['lines'] += rest
        elif rest:
            sec[1] = '\n'.join(sec[1].split('\n') + rest)


def _read(doc, name):
    sec = doc.section(name)
    got, wrong = _words(doc, sec) if sec else ([] if name == 'uses' else {}, None)
    if wrong:
        raise IncError(f'`{name}` cannot be read: {wrong}')
    return got


def _uses(doc):
    return _read(doc, 'uses')


def _apply_use(doc, op, add):
    """`add use of House: Contact` takes a word of another context, `add use of House` names the context alone"""
    ctx, word = op.field.rsplit(' of ', 1)[-1], op.value
    say = f'{"add" if add else "remove"} use of {ctx}' + (f': {word}' if word else '')
    have = _uses(doc)
    there = any(n == ctx and (word in ws if word else not ws) for n, ws in have)
    if add and there:
        raise IncError(f'{say}: ' + ('this spec takes it already' if word else 'this spec names it already'))
    if not add and not there:
        raise IncError(f'{say}: ' + (f'this spec does not take {word} from {ctx}' if word else f'this spec does not name {ctx} on its own'))
    flat = lambda xs: {(n, w) for n, ws in xs for w in (ws or [''])}
    want = flat(have) | {(ctx, word)} if add else flat(have) - {(ctx, word)}
    sec = _section_for(doc, 'uses')
    done = False
    for holder, i in _lines(sec):
        pre, code, note = _split(_raw(holder, i))
        name, colon, words = code.rstrip(',').partition(':')
        names = [w.strip() for w in (words if colon else name).split(',') if w.strip()]
        comma = ',' if code.endswith(',') else ''
        if word and colon and name.strip() == ctx and (word in names if not add else not note.strip()):   # a comment is about the words it stands behind
            names = names + [word] if add else [w for w in names if w != word]
            if names:
                _put(holder, i, f'{pre}{name.strip()}: {", ".join(names)}{comma}{note}')
            else:
                _drop_line(sec, holder, i)
            done = True
        elif not word and not colon and not add and ctx in names:
            names.remove(ctx)
            if names:
                _put(holder, i, (pre or ' ') + ', '.join(names) + comma + note)
            else:
                _drop_line(sec, holder, i)
            done = True
        if done:
            break
    if not done and add and word:
        _new_line(sec, f'{ctx}: {word}')
    elif not done and add:                                  # a context alone stands on the line of the word `uses`
        pre, code, note = _split(_raw(sec, 1))
        plain = code if ':' not in code else ''
        _put(sec, 1, ' ' + (plain.rstrip(',') + ', ' if plain else '') + ctx + (',' if plain.endswith(',') else '') + note)
        if code and ':' in code:                            # `uses House: Owner` on that line: the words get a line of their own
            _new_line(sec, code)
    try:
        got = flat(_uses(doc))
    except IncError:
        got = None
    if got != want:
        raise IncError(f'{say}: cannot be written into this `uses`; write each context that gives words on one line of its own, '
                       f'with all its words')
    _gone_when_empty(doc, sec)


def _published(doc):
    return _read(doc, 'publishes')


def _apply_published(doc, op, add):
    """`add published Contact(name, code)` gives a word to other contexts; `add published field to Contact: code` one more
    of its fields. What is given must be a term of this glossary with those fields: fllc says the rest (L4)."""
    whole = op.what == 'published'
    word, field = (op.field, None) if whole else (op.field.rsplit('.', 1)[0], op.value)
    fields = [f.strip() for f in op.value.split(',') if f.strip()] if whole else [field]
    say = f'{"add" if add else "remove"} published ' + (_entry(word, fields) if whole else f'field {field} {"to" if add else "from"} {word}')
    if len(set(fields)) < len(fields):
        raise IncError(f'{say}: {next(f for f in fields if fields.count(f) > 1)} stands twice')
    have = _published(doc)
    _may_publish(doc, say, have, word, fields, whole, add)
    want = {w: list(fs) for w, fs in have.items()}
    if whole and add:
        want[word] = fields
    elif whole:
        del want[word]
    else:
        want[word] = want[word] + [field] if add else [f for f in want[word] if f != field]
    sec = _section_for(doc, 'publishes')
    _write_published(sec, word, want.get(word), new=whole and add)
    try:
        got = {w: sorted(fs) for w, fs in _published(doc).items()}
    except IncError:
        got = None
    if got != {w: sorted(fs) for w, fs in want.items()}:   # the grammar holds every word with its fields on one line: not met
        raise IncError(f'{say}: cannot be written into this `publishes`')
    _gone_when_empty(doc, sec)


def _may_publish(doc, say, have, word, fields, whole, add):
    """refuse what does not fit this spec. have: {word: fields} that it publishes now"""
    there = doc.section('publishes')
    said = [re.match(r'[A-Z][A-Za-z ]*?(?=\s*(?:\(|$))', e) for e in fllc.split_top(' '.join(
        _split(_raw(h, i))[1] for h, i in (_lines(there) if there else [])))]
    twice = sorted({m.group() for m in said if m and [x.group() for x in said if x].count(m.group()) > 1})
    if twice:
        raise IncError(f'{say}: `publishes` names {twice[0]} twice; write it once first')
    if add:
        found = doc.find(word)
        if not found or found[0] != 'glossary':
            raise IncError(f'{say}: {word} is not a term of the glossary' + like(word, doc.named('glossary')))
        missing = [f for f in fields if f not in term_model(found[2])[1]]
        if missing:
            raise IncError(f'{say}: {word} has no field {missing[0]}' + meant(missing[0], term_model(found[2])[1]))
    if whole and add and word in have:
        raise IncError(f'{say}: it is published already ({_entry(word, have[word])}); give one more field with '
                       f'`add published field to {word}: <field>`')
    if not whole and word not in have:
        raise IncError(f'{say}: {word} is not published; publish it with `add published {_entry(word, fields)}`')
    if whole and not add and word not in have:
        raise IncError(f'{say}: {word} is not published')
    if whole and not add and sorted(have[word]) != sorted(fields):
        raise IncError(f'{say}: it is "{_entry(word, have[word])}" (written against another spec)')
    if not whole and add and fields[0] in have[word]:
        raise IncError(f'{say}: it is published already')
    if not whole and not add and fields[0] not in have[word]:
        raise IncError(f'{say}: it is not published ({_entry(word, have[word])})')


def _write_published(sec, word, fields, new):
    """this word with these fields; fields None: no longer there. new: behind the last word, else where it stands"""
    lines = _lines(sec)
    if new:
        last = next(((h, i) for h, i in reversed(lines) if _split(_raw(h, i))[1]), (sec, 1))
        pre, code, note = _split(_raw(*last))
        _put(*last, (pre or ' ') + (code + ', ' if code else '') + _entry(word, fields) + note)
        return
    name_of = lambda e: re.match(r'([A-Z][A-Za-z ]*?)\s*(?:\(|$)', e).group(1)
    for holder, i in lines:
        pre, code, note = _split(_raw(holder, i))
        comma = ',' if code.endswith(',') else ''
        try:
            parts = fllc.split_top(code.rstrip(','))
            at = [name_of(e) for e in parts].index(word)
        except (ValueError, AttributeError):
            continue
        if fields is None:
            parts.pop(at)
        else:
            parts[at] = _entry(word, fields)
        if parts:
            _put(holder, i, (pre or ' ') + ', '.join(parts) + comma + note)
        else:
            _drop_line(sec, holder, i)
        break
