"""Words of other contexts (`uses Household: Owner`): find the spec file that gives them and write them out in the spec that takes them."""
import contextlib, os, re
import grammar, reader
from reader import SpecError
from core.texts import SECTIONS, one_word, split_top


KERNEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'kernel')
OTHERS = None      # `--others <folder>`: the other spec files as a story over several files leaves them (see `find_context`)


@contextlib.contextmanager
def beside(folder):
    """with beside(folder): …   words of other contexts are looked for in this folder first (`--others <folder>`)"""
    global OTHERS
    kept, OTHERS = OTHERS, folder
    try:
        yield
    finally:
        OTHERS = kept


def contexts_in(name, folder):
    """the .fll files in this folder whose `context <name>` it is, in the order of their names"""
    found = []
    for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
        if f.endswith('.fll'):
            p = os.path.join(folder, f)
            with open(p, encoding='utf-8', errors='replace') as g:      # only its first lines are looked at here
                head = g.read(400)
            if re.search(r'^context ' + re.escape(name) + r'\s*$', head, re.M):
                found.append(p)
    return found


def context_in(name, folder):
    """the first of them"""
    return (contexts_in(name, folder) or [None])[0]


def find_context(name, near):
    """the .fll file whose `context <name>` it is, in the spec's folder, its parent folder, a sibling folder or a folder below;
    a `Kernel.…` context always stands in kernel/. When OTHERS names a folder, a file in that folder itself comes first: a
    context that has no file there is looked for from the spec, as always, and never around that folder"""
    kernel = [KERNEL] if name.startswith('Kernel.') else []
    there = contexts_in(name, OTHERS) if OTHERS and not kernel else []
    if len(there) > 1:                                     # which of them the story left, nobody can tell
        raise SpecError(f'--others {OTHERS}: {" and ".join(os.path.basename(p) for p in there)} both say `context {name}`; '
                        f'keep one file per context in that folder')
    if there:
        return there[0]
    if not near and not kernel:
        return None
    base = os.path.dirname(os.path.abspath(near or kernel[0]))
    parent = os.path.dirname(base)
    for d in kernel or [base, parent] + [os.path.join(f, x) for f in (parent, base) for x in sorted(os.listdir(f))]:
        found = context_in(name, d)
        if found:
            return found
    return None


def not_given(message, others=None):
    """`X does not publish W`, with where the part of a story that gives the word is looked for"""
    if others:
        return f'{message}. --others {others} holds no spec file that gives it'
    return (f'{message}. When another file gives it in its own part of this story, apply that part first and say where the '
            f'result stands: --others <folder>')


def take(name, words, src, bad, note):
    """what `uses <name>: <words>` brings along from the file src: ([(term, its lines)], {setting: value})"""
    with open(src, encoding='utf-8') as f:
        there = reader.file(f.read())
    if there.wrong:
        raise SpecError('line %d, column %d: %s' % there.wrong[0])
    public, terms, got = there.publishes, {e['name']: e for e in there.entries}, {}
    for w in words:
        if w not in public or w not in terms:
            bad(f'{name} does not publish {w}' + (f' (it publishes {", ".join(public)})' if public else ' (it publishes nothing)'))
        else:
            got[w] = [f for f in terms[w]['fields'] if f[0] in public[w]]
    for w, fields in got.items():                          # a field that holds a thing: that thing must be there too
        for f, t, _ in fields:
            T = t.get('T')
            if T in terms and T not in got and T != 'Person':
                bad(f'{w}.{f} is about a {T}: take that word too, "{name}: {", ".join([*got, T])}"')
    # a meaning comes along when all it speaks of does: no field, word or function that this context does not get
    hidden = {f for e in terms.values() for f, _, _ in e['fields']} - {f for fs in got.values() for f, _, _ in fs}
    alien = [T for T in terms if T not in got and T != 'Person']
    states = {(v, T) for T, e in terms.items() for f in e['fields'] if T not in got or f not in got[T] for v in f[1].get('vals', ())}
    lines = [(w, m) for w in got for m in terms[w]['says']]
    gone = [m for e in terms.values() for m in e['says'] if m['text'] not in {x['text'] for _, x in lines}]

    def speaks(l):
        body = re.sub(r'"[^"]*"', '', l['text'])
        return (any(f in hidden for f in re.findall(r'\.(\w+)', body)) or any(re.search(rf'\b{re.escape(T)}s?\b', body) for T in alien)
                or any(re.search(rf'\b{re.escape(v)} {re.escape(T)}\b', body) for v, T in states)
                or any(re.search(rf'\b{g["function"]}\(' if 'function' in g else rf'\bis (?:not )?{re.escape(g["word"])}\b', body)
                       for g in gone if g['text'] != l['text']))
    while True:
        out = [x for x in lines if speaks(x[1])]
        if not out:
            break
        lines = [x for x in lines if x not in out]
        gone += [l for _, l in out]
    for w in got:
        for l in terms[w]['says']:
            if (w, l) not in lines:
                note(f'{name}.{w} comes without "{re.split(" means | gives ", l["text"])[0]}": it speaks of something that is not taken or not published')
    said = ' '.join(l['text'] for _, l in lines)
    for r in there.relations:                              # less is taken for granted then, so what is proved here still holds
        if any(re.search(rf'\b{n}\b', said) and re.search(rf'\b{n}\b', r) for n, _ in there.settings):
            note(f'{name}: `where {r}` does not come along: write it under `settings` in {name} only, no proof here counts on it')
    return ([(w, [f'{w}{" is a Person" * terms[w]["person"]}: {terms[w]["def"]}', f'published by {name}'] + ([', '.join(f[2] for f in fields)] if fields else []),
              [l for l in terms[w]['says'] if (w, l) in lines]) for w, fields in got.items()],
            {n: v for n, v in there.settings if re.search(rf'\b{n}\b', said)})


def link(text, path=None, findings=None):
    """the spec with the words it takes from other contexts (`uses Household: Owner`) written out in its own glossary, each
    with a line `published by <Context>`. What comes out stands on its own: a tool can read it without the other files. A
    spec that takes no words comes back as it is. Errors go to findings, or are raised when there is no such list."""
    here = reader.file(text)
    if not any(words for _, words in here.uses):
        return text
    found = [] if findings is None else findings
    before = len(found)
    words, values = brought(here, path, found)
    errors = [m for level, _, m in found[before:] if level == 'error']
    if errors and findings is None:
        raise SpecError('; '.join(errors))
    return written_out(text, list(dict.fromkeys(n for n, _ in here.uses)), words, values)


def brought(here, path, found):
    """what a spec takes from other contexts: ([(word, its lines)], {setting: value}). What is wrong with it goes to found"""
    bad = lambda m: found.append(('error', 'L2', m))
    own = {e['name'] for e in here.entries}
    head = lambda l: l['function'] + '()' if 'function' in l else '"is ' + l['word'] + '"'
    mine = {head(l) for e in here.entries for l in e['says']}
    sets = {n for n, _ in here.settings}
    taken, new, values, wanted = {}, [], {}, {}
    for name, words in here.uses:                          # words of one context on several lines are one list
        if words:
            wanted[name] = list(dict.fromkeys(wanted.get(name, []) + words))
    for name, words in wanted.items():
        src = find_context(name, path)
        if src is None:
            if path or name.startswith('Kernel.'):
                bad(f'uses {name}, but there is no spec of context {name} near this one')
            else:
                found.append(('warn', 'O1', f'uses {name}, whose words were not read: this text has no place to look from'))
            continue
        try:
            got, vals = take(name, words, src, bad, lambda m: found.append(('info', 'L6', m)))
        except SpecError as e:
            raise SpecError(f'{os.path.relpath(src)} (used as {name}): {e}')
        for w, lines, says in got:
            if w in own or w in taken:
                bad(f'{w} is a word of {name} and of {"this context" if w in own else taken[w]}: one of the two needs another name')
                continue
            for l in says:
                if head(l) in mine:
                    bad(f'{head(l)} comes with {name}.{w} and is also defined here: keep one')
                mine.add(head(l))
            taken[w] = name
            new.append((w, lines + [l['text'] for l in says]))
        for n, v in vals.items():
            if n in sets or n in values:
                bad(f'setting {n} comes with the words of {name}: take it out of ' + ('the settings here' if n in sets else 'one of the two'))
            else:
                values[n] = v
    return new, values


def written_out(text, uses, new, values):
    """the text with these words in its glossary and these settings among its own; every other line stays as it is"""
    out, cur, at, said = [], None, {}, {}
    for raw in text.split('\n'):                           # only where to write
        line = grammar.uncomment(raw)
        if line.strip() and not line.startswith(' '):
            cur = line.split()[0]
            if cur == 'uses':
                raw = 'uses ' + ', '.join(uses)
            at.setdefault(cur, len(out) + 1)
        elif cur == 'uses' and line.strip():             # what is said behind a word goes with it
            for w in split_top(line.partition(':')[2]) if len(raw) > len(line) else ():
                said[w] = '  ' + raw[len(line):].strip()
            continue
        elif cur == 'glossary' and line.strip():
            at.setdefault('indent', len(line) - len(line.lstrip()))
        out.append(raw)
    pad = ' ' * at.get('indent', 2)
    words = [pad + ('' if i == 0 else '  ') + l + (said.get(w, '') if i == 1 else '') for w, lines in new for i, l in enumerate(lines)]
    sets_line = ['  ' + ', '.join(f'{n} {v}' for n, v in values.items()) + (',' if 'settings' in at else '')] if values else []
    if 'glossary' not in at:
        at['glossary'], words = at.get('publishes', at['uses']), (['glossary'] + words if words else [])
    if 'settings' not in at and sets_line:
        at['settings'] = next((i for i, l in enumerate(out) if l.split()[:1] and l.split()[0] in SECTIONS[4:] and not l.startswith(' ')), len(out))
        sets_line = ['settings'] + sets_line
    for k, lines in sorted((('glossary', words), ('settings', sets_line)), key=lambda x: -at.get(x[0], 0)):
        if lines:
            out[at[k]:at[k]] = lines
    return '\n'.join(out)


def read_spec(path):
    """the text of a spec with the words it uses from other contexts written out: what a tool works on"""
    if path.endswith('.fli'):
        raise SpecError(f'{path} is a story, not a spec. Name the spec that it is about first')
    with open(path, encoding='utf-8') as f:
        return link(f.read(), path)


def join_terms(text):
    """multi-word glossary terms ("Work order") become one word ("WorkOrder") everywhere in the spec"""
    names = [e['name'] for e in reader.file(text).entries if ' ' in e['name']]
    for n in sorted(names, key=len, reverse=True):             # not in a text between quotes: that is the text itself
        text = re.sub(r'"[^"\n]*"|\b' + re.escape(n) + r'\b', lambda m: m.group() if m.group().startswith('"') else one_word(n), text)
    return text, names
