"""Pieces of a text of FLL, for tools that change or search one without its tree: split at commas, find a word outside brackets
and quotes, cut into words. And what a command makes of a text that is sent to it (`trimmed`, `cut at 80`)."""
import functools, re
from reader import SpecError


def split_top(s, sep=','):
    out, depth, cur, q = [], 0, '', False
    for ch in s:
        if ch == '"':
            q = not q
        if not q and ch == '(':
            depth += 1
        elif not q and ch == ')':
            depth -= 1
        if ch == sep and depth == 0 and not q:
            out.append(cur); cur = ''
        else:
            cur += ch
    out.append(cur)
    return [x.strip() for x in out if x.strip()]


def top_find(text, word, last=True):
    """where ` word ` stands outside brackets and quotes (the last or the first place), or -1"""
    depth, q, found = 0, False, -1
    for i, ch in enumerate(text):
        if ch == '"':
            q = not q
        elif not q and ch in '([':
            depth += 1
        elif not q and ch in ')]':
            depth -= 1
        elif not q and depth == 0 and ch == ' ' and text.startswith(word + ' ', i + 1):
            found = i
            if not last:
                return i
    return found


SECTIONS = ['context', 'uses', 'publishes', 'glossary', 'settings', 'refusals', 'commands', 'rules', 'invariants', 'promises', 'axioms',
            'obligations', 'queries']


TOK = re.compile(r'\s*("[^"]*"|\.\.|≤|≥|≠|<=|>=|!=|[A-Za-z_][A-Za-z0-9_]*|\d+|[=<>+\-×÷*/():,.;\[\]|])')


def split_when(body):
    """`when <guard>, <effects>`: the first comma outside brackets and quotes ends the guard."""
    if not body.startswith('when '):
        return None
    depth = 0
    for i, ch in enumerate(re.sub(r'"[^"]*"', lambda m: '_' * len(m.group()), body)):
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        elif ch == ',' and depth == 0:
            return body[5:i].strip(), body[i + 1:].strip()
    return None


def tokenize(s):
    return list(_tokens(s))


@functools.lru_cache(4096)
def _tokens(s):
    s = s.strip()
    pos, out = 0, []
    while pos < len(s):
        m = TOK.match(s, pos)
        if not m or m.end() == pos:
            raise SpecError(f'cannot read "{s[pos:pos+20]}"')
        t = m.group(1)
        out.append({'<=': '≤', '>=': '≥', '!=': '≠', '*': '×', '/': '÷'}.get(t, t))
        pos = m.end()
    return out


one_word = lambda n: ''.join(w[0].upper() + w[1:] for w in n.split())


# ---------------------------------------------------------------- a text that is sent
WHITE = '\t\n\v\f\r \xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff'


def sent(ft, text):
    """a text as the rules of a command read it: what was sent, trimmed and cut as the input says (`title text trimmed cut at 80`).
    Trimmed first: white space at its start and its end is dropped. Then cut: what is longer keeps its first 80 characters.
    White space and a character are what JavaScript takes for them (`trim()`, `slice(0, 80)`: loop/CONTRACT.md), so a sign
    outside the first 65,536 of Unicode counts as two characters, and a cut can leave half of one"""
    if ft.get('trimmed'):
        text = text.strip(WHITE)
    if ft.get('cut') is None or len(text) <= ft['cut'] // 2:
        return text
    return text.encode('utf-16-le', 'surrogatepass')[:2 * ft['cut']].decode('utf-16-le', 'surrogatepass')


def can_be_read(ft, text):
    """is there a text that the rules read as this one? Not one with white space in front of a trimmed text, or behind it (unless
    the cut fell there), nor one that is longer than the cut"""
    size, cut = len(text.encode('utf-16-le', 'surrogatepass')) // 2, ft.get('cut')
    if cut is not None and size > cut:
        return False
    return not ft.get('trimmed') or text == text.lstrip(WHITE) and (text == text.rstrip(WHITE) or size == cut)


def shape_words(ft):
    """what is done to a text that is sent, as a spec writes it: '', 'trimmed', 'cut at 80' or 'trimmed cut at 80'"""
    return ' '.join((['trimmed'] if ft.get('trimmed') else []) + ([f'cut at {ft["cut"]}'] if ft.get('cut') is not None else []))


def says(names, word='and'):
    """these names in one line: `a, b and c`"""
    names = list(names)
    return names[0] if len(names) == 1 else f'{", ".join(names[:-1])} {word} {names[-1]}'


def many(word):
    """a word for more than one: Boxes"""
    return word[:-1] + 'ies' if re.search(r'[^aeiou]y$', word) else word + ('es' if re.search(r'(s|x|z|ch|sh)$', word) else 's')


def low(name):
    """Open Item, max_people -> open item, max people"""
    return name.replace('_', ' ') if name.isupper() else re.sub(r'\b[A-Z](?=[a-z])', lambda m: m.group().lower(), name.replace('_', ' '))


def sentence(text):
    return text[:1].upper() + text[1:]
