"""A term of the glossary taken apart: its definition, its fields with their types, its meanings; and written back."""
import re
from .lines import IncError, _code, _cut, _indent, _parts, _swap, norm, strip_comment


MEANING = re.compile(r'(?:(\w+)\(.*?\) (?:gives|means)|\w+ is (.+?) means) .+$')


def term_body(it):
    """how fllc reads a term: (last line of its definition, [lines of a group of fields], [(name, lines) of a meaning])"""
    lines = it['lines']
    sub = [i for i in range(1, len(lines)) if strip_comment(lines[i]).strip()]
    ind = lambda i: len(lines[i]) - len(lines[i].lstrip())
    groups, base = [], min((ind(i) for i in sub), default=0)
    for i in sub:
        if ind(i) == base or not groups:
            groups.append([i])
        else:
            groups[-1].append(i)
    head, text = 0, norm(strip_comment(lines[0]))
    while groups and not text.endswith('.'):               # a definition may wrap onto more lines
        g = groups.pop(0)
        head, text = g[-1], norm(_code(lines, g)[0])
    fields, meanings = [], []
    for g in groups:
        m = MEANING.match(norm(_code(lines, g)[0]))
        if m:
            meanings.append((meaning_name(m), g))
        else:
            fields.append(g)
    return head, fields, meanings


def definition_of(it):
    """the name of a term and its definition on one line, also when it goes on over more lines"""
    return norm(' '.join(strip_comment(l) for l in it['lines'][:term_body(it)[0] + 1]))


def set_definition(it, old, new):
    """gives a term another definition. One over several lines becomes one line, with the comments of those lines behind it"""
    head = term_body(it)[0]
    if not head:
        it['lines'][0] = it['lines'][0].replace(old, new, 1)
        return
    said = definition_of(it)
    notes = [l[len(strip_comment(l)):].strip() for l in it['lines'][:head + 1]]
    it['lines'][:head + 1] = ['  '.join([' ' * it['indent'] + said[:len(said) - len(old)] + new, *filter(None, notes)])]


def meaning_name(m):
    return m.group(1) + '()' if m.group(1) else 'is ' + norm(m.group(2)).lower()


def term_fields(it):
    """the fields of a term, in order: [Part]"""
    return [p for g in term_body(it)[1] for p in _parts(it['lines'], g)]


def field_named(it, name):
    return next((p for p in term_fields(it) if p.text.split()[0] == name), None)


def type_of(part):
    return norm(part.text.partition(' ')[2])


def values_of(typ):
    """`optional a | b fixed` as (`optional `, [a, b], ` fixed`); None when it is no list of values"""
    m = re.match(r'(optional )?(\w+(?: ?\| ?\w+)+)( fixed)?$', typ)
    return (m.group(1) or '', [v.strip() for v in m.group(2).split('|')], m.group(3) or '') if m else None


def spaced(typ):
    """`a|b` as `a | b`"""
    v = values_of(typ)
    return v[0] + ' | '.join(v[1]) + v[2] if v else typ


def term_canonical(it):
    _, _, meanings = term_body(it)
    fs = []
    for p in term_fields(it):
        v = values_of(type_of(p))
        fs.append(p.text.split()[0] + ' ' + (v[0] + ' | '.join(sorted(v[1])) + v[2] if v else type_of(p)))
    ms = [norm(_code(it['lines'], g)[0]) for _, g in meanings]
    return definition_of(it) + ' ' + ', '.join(sorted(fs)) + ' ; '.join([''] + sorted(ms))


def term_model(it):
    """what a term says, as fllc reads it: (definition, {field: type}, {meaning: its line})"""
    _, groups, meanings = term_body(it)
    return (definition_of(it),
            {p.text.split()[0]: spaced(type_of(p)) for p in term_fields(it)},
            {n: norm(_code(it['lines'], g)[0]) for n, g in meanings})


def _write_term(it, model):
    """a term laid out anew: for a layout in which one part cannot be changed on its own. No comment is lost."""
    ind = ' ' * _indent(it)
    notes = [l[len(strip_comment(l)):].strip() for l in it['lines']]
    end = len(it['lines'])
    while end and not it['lines'][end - 1].strip():
        end -= 1
    blank = it['lines'][end:]
    definition, fields, meanings = model
    it['lines'] = [' ' * it['indent'] + definition] + ([ind + ', '.join(f'{k} {v}' for k, v in fields.items())] if fields else [])
    it['lines'] += [ind + m for m in meanings.values()] + [ind + n for n in notes if n] + blank


def _checked(it, want, change):
    """change the lines of a term, and see to it that it then says just what it should"""
    keep = list(it['lines'])
    change()
    if term_model(it) != want:
        it['lines'] = keep
        _write_term(it, want)
        if term_model(it) != want:
            raise IncError(f'{it["key"]}: this change cannot be written into the term')


def _set_type(it, part, new):
    """another type for a field; of a list of values over several lines, only the line that changes is written"""
    text, fields, means = term_model(it)
    name, old = part.text.split()[0], type_of(part)
    want = (text, {**fields, name: spaced(norm(new))}, means)
    a, b = values_of(old), values_of(norm(new))

    def change():
        if a and b and (a[0], a[2]) == (b[0], b[2]) and abs(len(a[1]) - len(b[1])) == 1 and (
                set(b[1][:-1]) == set(a[1]) or set(b[1]) < set(a[1])):
            s, at = _code(it['lines'], range(part.start[0], part.end[0] + 1))
            lo, hi = at.index(part.start), at.index((part.end[0], part.end[1] - 1)) + 1
            words = list(re.finditer(r'\w+', s[lo:hi]))
            words = words[len(words) - len(a[1]) - bool(a[2]):][:len(a[1])]
            place = lambda k: at[lo + k]
            if len(b[1]) > len(a[1]):
                i, x = place(words[-1].end() - 1)
                it['lines'][i] = it['lines'][i][:x + 1] + ' | ' + b[1][-1] + it['lines'][i][x + 1:]
            else:
                k = next(i for i, v in enumerate(a[1]) if v not in b[1])
                if k:
                    i, x = place(words[k - 1].end() - 1)
                    j, y = place(words[k].end() - 1)
                    _cut(it, (i, x + 1), (j, y + 1))
                else:
                    _cut(it, place(words[0].start()), place(words[1].start()))
        else:
            _swap(it, part, f'{name} {new}')
    _checked(it, want, change)
