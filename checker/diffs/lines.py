"""The code of a few lines of a spec, split at its commas, and changed in place: comments and layout stay as they are."""
import re
import fllc, grammar


class IncError(Exception):
    pass


def norm(s):
    return ' '.join(s.split())


def strip_comment(line):
    return fllc.uncomment(line)


SETTING = re.compile(r'(\w+)\s+(\[[^\]]*\]|[\d:\-]+)')          # as fllc reads them


class Part:
    """a piece of the code of some lines: its text, and where it starts and ends as (line, column)"""
    def __init__(self, text, start, end):
        self.text, self.start, self.end = text, start, end


def _code(lines, idx):
    """the code of these lines as one text, and the place of every character of it"""
    s, at = '', []
    for i in idx:
        c = strip_comment(lines[i])
        lead = len(c) - len(c.lstrip())
        s += c[lead:] + ' '
        at += [(i, j) for j in range(lead, len(c) + 1)]
    return s, at


def _parts(lines, idx):
    """`name text, capacity count` over these lines, split at its commas"""
    s, at = _code(lines, idx)
    out, a, depth, q = [], 0, 0, False
    for b, ch in enumerate(s + ','):
        q ^= ch == '"'
        depth += 0 if q else (ch in '([') - (ch in ')]')
        if ch == ',' and (depth == 0 and not q or b == len(s)):
            text = s[a:b].strip()
            if text:
                x = a + len(s[a:b]) - len(s[a:b].lstrip())
                out.append(Part(text, at[x], (at[x + len(text) - 1][0], at[x + len(text) - 1][1] + 1)))
            a = b + 1
    return out


RELATION = re.compile(r'\s*where\s+(?!\[|[\d:\-]+\s*(?:,|$))')       # `where minimum ≤ maximum`: a line of its own


def relations(it):
    """[(the line, `where …`)]: what the settings keep to"""
    return [(i, norm(strip_comment(l))) for i, l in enumerate(it['lines']) if RELATION.match(strip_comment(l))]


def setting_parts(it):
    own = {i for i, _ in relations(it)}
    s, at = _code(it['lines'], [i for i in range(len(it['lines'])) if i not in own])
    return [Part(m.group(0), at[m.start()], (at[m.end() - 1][0], at[m.end() - 1][1] + 1)) for m in SETTING.finditer(s)]


def _cut(it, a, b):
    """take the code from place a up to place b away; a line that keeps no code goes, but not its comment"""
    lines = it['lines']
    for i in range(a[0], b[0] + 1):
        c = strip_comment(lines[i])
        if not c.strip():
            continue
        x = max(a[1] if i == a[0] else 0, len(c) - len(c.lstrip()))
        y = b[1] if i == b[0] else len(c)
        rest = (c[:x] + c[y:]).rstrip()
        note = lines[i][len(c):]
        if not rest.strip():
            rest, note = '', (' ' * (len(c) - len(c.lstrip())) + note.lstrip() if note.strip() else None)
        lines[i] = None if note is None else rest + note
    lines[:] = [l for l in lines if l is not None]


def _swap(it, part, new):
    """write `new` where this part stands"""
    (i, x), (j, y) = part.start, part.end
    if i == j:
        it['lines'][i] = it['lines'][i][:x] + new + it['lines'][i][y:]
        return
    comma = re.match(r'\s*,\s*', strip_comment(it['lines'][j])[y:])
    it['lines'][i] = it['lines'][i][:x] + new + (',' if comma else '') + it['lines'][i][len(strip_comment(it['lines'][i])):]
    _cut(it, (i + 1, 0), (j, y + (comma.end() if comma else 0)))


def _append(it, parts, new, width=118):
    """put `new` behind the last part, on a line of its own when that line is full"""
    i, x = parts[-1].end
    l = it['lines'][i]
    if len(strip_comment(l)) + len(new) + 2 <= width:
        it['lines'][i] = l[:x] + ', ' + new + l[x:]
    else:
        first = it['lines'][parts[0].start[0]]
        if not strip_comment(l)[x:].lstrip().startswith(','):
            it['lines'][i] = l[:x] + ',' + l[x:]
        it['lines'].insert(i + 1, ' ' * (len(first) - len(first.lstrip())) + new)


def _drop(it, parts, part):
    """take one part away, with one comma"""
    k = parts.index(part)
    comma = lambda p: re.match(r'\s*,\s*', strip_comment(it['lines'][p.end[0]])[p.end[1]:])
    if comma(part):
        stop = (part.end[0], part.end[1] + comma(part).end())
        _cut(it, part.start, stop)
    elif k and comma(parts[k - 1]):
        _cut(it, parts[k - 1].end, part.end)
    else:
        _cut(it, part.start, part.end)


def _lines(sec):
    """the lines of a section that can hold something: [(holder, index)], the line after the section's word first"""
    return [(sec, 1)] + [(it, i) for it in sec[2] for i in range(len(it['lines']))]


def _raw(holder, i):
    return holder[1].split('\n')[0] if isinstance(holder, list) else holder['lines'][i]


def _put(holder, i, raw):
    if isinstance(holder, list):
        holder[1] = '\n'.join([raw] + holder[1].split('\n')[1:])
    else:
        holder['lines'][i] = raw


def _split(raw):
    """a line as (what stands before it, what it says, the comment behind it)"""
    code = strip_comment(raw)
    return code[:len(code) - len(code.lstrip())], code.strip(), raw[len(code.rstrip()):]


def _empty(sec):
    return not strip_comment(sec[1].split('\n')[0]).strip() and not any(strip_comment(l).strip() for it in sec[2] for l in it['lines'])


def _words(doc, sec):
    """a section `uses` or `publishes` as the grammar reads it: ([(context, [its words])] or {word: [its fields]}, None), or
    (None, the first mistake) when it cannot be read. Only that section is read: the names of several words come from the spec"""
    if _empty(sec):
        return ([] if sec[0] == 'uses' else {}), None
    text = '\n'.join([sec[0] + (sec[1] or '')] + [l for it in sec[2] for l in it['lines']])
    f = fllc.file('context X\n' + text + '\n', tuple(sorted(set(grammar.several(doc.text())))))
    if f.wrong:
        n, _, why = f.wrong[0]
        return None, f'{why}, at: {grammar.uncomment(text.split(chr(10))[n - 2]).strip()}'
    return (f.uses if sec[0] == 'uses' else dict(f.publishes)), None


def _entry(word, fields):
    return word + (f'({", ".join(fields)})' if fields else '')


def _indent(it):
    """how far the lines under a term stand"""
    return min((len(l) - len(l.lstrip()) for l in it['lines'][1:] if strip_comment(l).strip()), default=it['indent'] + 2)


def conjuncts(cond):
    """split a condition on top-level `and`"""
    out, depth, cur, toks = [], 0, [], cond.split(' ')
    for w in toks:
        depth += w.count('(') - w.count(')')
        if w == 'and' and depth == 0:
            out.append(' '.join(cur)); cur = []
        else:
            cur.append(w)
    out.append(' '.join(cur))
    return [norm(c) for c in out if c.strip()]
