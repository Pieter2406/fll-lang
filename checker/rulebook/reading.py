"""The spec files of a folder, and what a text of a spec speaks of: the names in it, by the same words the checker reads."""
import collections, os, re
import drift, fllc, glob, increments


KINDS = {'commands': 'command', 'rules': 'rule', 'invariants': 'invariant', 'promises': 'promise', 'axioms': 'axiom',
         'obligations': 'obligation', 'queries': 'query', 'glossary': 'word'}


class Ask(Exception):
    """a question that cannot be answered as it stands"""


def spaced(t):
    """camelCase and under_scores as words, for the search"""
    return re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', t.replace('_', ' ').replace('.', ' '))


def raw(it):
    lines = list(it['lines'])
    while len(lines) > 1 and not lines[-1].strip():
        lines.pop()
    pad = min(len(l) - len(l.lstrip()) for l in lines if l.strip())
    return '\n'.join(l[pad:] for l in lines)


def parts(text):
    """[(kind, name, text as written, line)] of a spec; an effect-less line such as `apply …` belongs to its command"""
    doc, lines, out, seen = increments.Doc(text), text.split('\n'), [], collections.Counter()
    for section, _, its in doc.sections:
        for it in its:
            if section in KINDS and it['key'] and not it['key'].startswith('+'):
                first = it['lines'][0]
                at = [i for i, l in enumerate(lines, 1) if l == first]
                out.append((KINDS[section], it['key'], raw(it), at[min(seen[first], len(at) - 1)] if at else 0, it.get('block')))
                seen[first] += 1
    return out


class Reader:
    """what one spec speaks of: the names in a text of it, by the same words the checker reads"""

    def __init__(self, spec):
        self.s = spec
        self.name = {T: re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', T) for T in spec.terms}
        self.meanings = [(f'{" ".join(ph)}', b, T) for _, ph, b, T in spec.preds]

    def direct(self, text, prose=False):
        """{(kind, name)} that a text names; in prose only a word written as the glossary writes it"""
        code = text if prose else re.sub(r'"[^"]*"', '""', text)
        low, out = code.lower(), set()
        for T, n in self.name.items():
            if re.search(rf'\b(?:{re.escape(T)}|{re.escape(n)})\b', code) or not prose and re.search(rf'\b{re.escape(n.lower()).replace(chr(92) + " ", "[ _]")}\b', low):
                out.add(('word', T))
        out |= {('limit', n) for n in [*self.s.settings, *self.s.list_settings] if re.search(rf'\b{n}\b', code)}
        if not prose:
            out |= {('function', f) for f in self.s.funcs if re.search(rf'\b{f}\(', code)}
            out |= {('meaning', ph) for ph, _, _ in self.meanings if re.search(rf'\b{re.escape(ph)}\b', low)}
        return out

    def through(self, text, start=()):
        """what a rule speaks of: also the thing behind a field (`letter.whom.name`)"""
        out = self.direct(text) | set(start)
        words = set(re.findall(r'[A-Za-z_]\w*', text))
        todo = [n for k, n in out if k == 'word']
        while todo:
            for f, ft in self.s.terms[todo.pop()]['fields'].items():
                T = ft.get('T')
                if f in words and T in self.s.terms and ('word', T) not in out:
                    out.add(('word', T))
                    todo.append(T)
        return out


def below(root, end='.fll'):
    """the files with this ending in a folder and all below it"""
    return sorted(glob.glob(os.path.join(glob.escape(root), '**', '*' + end), recursive=True))


def specs(root, changed=None, passed=lambda f: False):
    """[(app, path, Spec, text as it stands)]; changed: {path: text} instead of the file. passed: is this file passed over?"""
    out = []
    for f in below(root):
        if passed(f):
            continue
        text = (changed or {}).get(os.path.abspath(f))
        if text is None:
            with open(f, encoding='utf-8') as h:
                text = h.read()
        try:
            out.append((drift.app_of(f, root), f, fllc.whole(text, f), text))
        except fllc.SpecError as e:
            raise Ask(f'{f}: {e}')
    if not out:
        raise Ask(f'there is no spec in {root}')
    return out
