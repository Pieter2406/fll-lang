"""Who may apply an increment (D7): anyone, but only an owner when it touches a statement of rank integrity or mandatory: the statement
itself, what a word means that it leans on, or the default of a setting that it reads. A rule says as much as its words and settings do."""
import os, re
import fllc
from core.words import Words
from .lines import IncError, norm
from .doc import Doc, fields_of
from .apply import apply_all
from .independence import touched_ids


STRONG = ('invariant', 'integrity', 'mandatory')
FILE = 'fll-owners.txt'                                        # one name on a line, `#` for a remark


def owners_of(path, named=None):
    """the owners of a spec: those that are named (`anna,bo`), or else those in the first FILE in its folder or a folder above it"""
    if named:
        return [n.strip() for n in named.split(',') if n.strip()]
    folder = os.path.dirname(os.path.abspath(path))
    while not os.path.exists(os.path.join(folder, FILE)):
        if os.path.exists(os.path.join(folder, '.git')) or folder == os.path.dirname(folder):
            return []                                          # not outside the repository of the spec
        folder = os.path.dirname(folder)
    with open(os.path.join(folder, FILE), encoding='utf-8') as f:
        return [n for line in f if (n := line.split('#')[0].strip())]


def strong_ids(text, inc, new=None):
    """the statements of these ranks that the increment adds, changes or retires (before or after)"""
    out = set()
    for t in (text, after(text, inc, new)):
        doc = Doc(t)
        for i in touched_ids([inc]):
            f = doc.find(i)
            if f and fields_of(f[0], f[2]).get('rank', ('',))[0] in STRONG:
                out.add(i)
    return sorted(out)


def after(text, inc, new=None):
    """the spec with the increment; new: when it is known already (an increment that is taken back does not apply)"""
    if new is not None:
        return new
    try:
        return apply_all(text, [inc])
    except IncError:
        return text


def meanings(text, path=None):
    """{statement of these ranks: {word or setting it leans on, also through another word: what the spec says of it}}"""
    spec = fllc.Spec(text, path)
    w, out = Words(spec), {}
    for r in spec.rules + spec.undone:
        if r['rank'] in STRONG and 'tmpl' not in r:             # one that commands share is there once for each
            out.setdefault(r['id'], {}).update(said(w, w.of_rule(r), w.settings_of_rule(r)))
    for x in spec.invariants + spec.promises:
        if x['rank'] in STRONG:
            c = fllc.reader.cond(x['text']) if x in spec.invariants else None
            out[x['id']] = said(w, w.asked(c), w.settings(c)) if c else said(w, *named(w, x['text']))
    for x in spec.axioms:                                       # plain text: its words mean what their definitions say
        if x['rank'] in STRONG:
            about = x['about'] or []
            out[x['id']] = {**{T: norm(spec.terms[T]['def']) for T in about if T in spec.terms}, **defaults(spec, about)}
    return out


def named(w, text):
    """the words, and the settings, in a sentence that is not read as a condition (a promise)"""
    code = re.sub(r'"[^"]*"', '""', text)
    low = norm(code).lower()
    return {n for f, n in w.funcs.items() if re.search(rf'\b{f.lower()} ?\(', low)} | {
        n for ws, n in w.phrases.items() if re.search(rf'\b{re.escape(" ".join(ws))}\b', low)}, {n for n in w.spec.values if re.search(rf'(?<![\w.]){n}\b', code)}


def defaults(spec, names):
    return {f'setting {n}': norm(spec.values[n]) for n in names if n in spec.values}


def said(w, ns, settings):
    names = settings | w.settings_through(ns)
    out = defaults(w.spec, names)
    out.update({f'`where {r}`': r for r in w.spec.relations if w.settings(fllc.reader.cond(r)) & names})
    for m in (w.spec.says[n] for n in w.through(ns)):
        name = f'{m["function"]}(…)' if 'function' in m else f'"is {m["word"]}"'
        how = m.get('how', 'means')                             # one that only `gives` is told by the definition of its term
        out[name] = (norm(m['text']), norm(w.spec.terms[m['term']]['def']) if how == 'gives' else '')
    return out


def weakened(text, inc, path=None, new=None):
    """[(word or setting, [statement])]: those that say something else after the increment, with the statements that lean on them and are
    not changed themselves. Whether a rule gets weaker or stronger is not asked: both change what it says"""
    was, now = meanings(text, path), meanings(after(text, inc, new), path)
    out = {}
    for i in set(was) & set(now):
        for word in set(was[i]) | set(now[i]):
            if was[i].get(word) != now[i].get(word):
                out.setdefault(word, set()).add(i)
    return [(word, sorted(ids)) for word, ids in sorted(out.items())]


def may_apply(text, inc, by, owners, path=None, new=None):
    """(may they?, why not)"""
    if by in owners:
        return True, ''
    only = f'only an owner ({", ".join(owners)}) may apply it' if owners else f'only an owner may apply it, and nobody is one: name them in {FILE} beside the spec'
    strong = strong_ids(text, inc, new)
    if strong:
        return False, f'{inc.name} touches {", ".join(strong)} (invariant or mandatory): {only}'
    try:
        words = weakened(text, inc, path, new)
    except fllc.SpecError as e:
        return False, f'{inc.name}: the spec cannot be read, so nobody can tell what its mandatory rules say ({e}): {only}'
    if words:
        told = '; '.join(f'{word}, which {", ".join(ids)} lean{"s" * (len(ids) == 1)} on' for word, ids in words)
        return False, f'{inc.name} changes {told} (invariant or mandatory): {only}'
    return True, ''
