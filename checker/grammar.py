#!/usr/bin/env python3
"""Is this well-formed FLL? Checks specs (.fll) and stories (.fli) against grammar/fll.grammar.

  python3 grammar.py FILE …                 every mistake with its line, its place and what could stand there; exit 1 when there is one
  python3 grammar.py --spec SPEC.fll STORY.fli   the spec names the words of several parts (Open item) that a story may use
  python3 grammar.py --tree FILE            how the grammar reads the file
  python3 grammar.py --rule Condition "a.x > 3 and b.y is open"   one piece of FLL: any rule of the grammar

Nothing is written here twice: the rules stand in grammar/fll.grammar and this program only reads and follows them, as
grammar/grammar.js does for the website. It says whether a sentence is FLL, not whether it is true: words, types and
proofs are the job of fllc.py. Needs nothing but Python (no z3), about a second for a large spec.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import ends

GRAMMAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'grammar', 'fll.grammar')
MARKS = {'SECTION': '\n§', 'ITEM': '\n•', 'LINE': '\n›'}
FLAT = ('context', 'uses', 'publishes', 'settings', 'refusals')       # every line is an ITEM
DEEP = ('glossary', 'commands')                           # the lines under an ITEM are LINEs
sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))


class GrammarError(Exception):
    """the grammar file itself is wrong"""


# ---------------------------------------------------------------- reading the grammar file
META = re.compile(r'''\s*(?:(#[^\n]*)|("[^"\n]*"|'[^'\n]*')|/((?:\\.|\[(?:\\.|[^\]\\])*\]|[^/\\\n])+)/|([A-Za-z][A-Za-z0-9]*)|([=|?*+!&()]))''')


def read_grammar(text):
    """{rule: (label, expression)} and {rule: [example]}. An expression is ('lit', s), ('re', s), ('ref', s), ('mark', s),
    ('end',), ('seq', [..]), ('alt', [..]), ('opt'|'star'|'plus'|'and'|'not', x)"""
    toks, pos, examples, waiting = [], 0, {}, []
    text = text.rstrip()
    while pos < len(text):
        m = META.match(text, pos)
        if not m:
            raise GrammarError(f'line {text.count(chr(10), 0, pos) + 1}: cannot read "{text[pos:pos + 30].strip()}"')
        start, pos = m.start(m.lastindex), m.end()
        if m.group(1):
            if m.group(1).startswith('# e.g. '):
                waiting.append(m.group(1)[7:])
            continue
        kind = ('', '', 'lit', 're', 'ref', 'op')[m.lastindex]
        first = kind == 'ref' and (start == 0 or text[start - 1] == '\n')       # a rule starts at the left edge
        toks.append(('rule' if first else kind, m.group(m.lastindex)[1:-1] if kind == 'lit' else m.group(m.lastindex)))
        if first:
            if waiting:
                examples[m.group(4)] = waiting
            waiting = []
    rules, i = {}, 0

    def alt():
        nonlocal i
        out = [seq()]
        while i < len(toks) and toks[i] == ('op', '|'):
            i += 1; out.append(seq())
        return out[0] if len(out) == 1 else ('alt', out)

    def seq():
        out = []
        while i < len(toks) and toks[i][0] != 'rule' and toks[i] not in (('op', '|'), ('op', ')')):
            out.append(item())
        if not out:
            raise GrammarError(f'{name}: nothing before "{toks[i][1] if i < len(toks) else "the end"}"')
        return out[0] if len(out) == 1 else ('seq', out)

    def item():
        nonlocal i
        k, v = toks[i]; i += 1
        if (k, v) in (('op', '!'), ('op', '&')):
            return ('not' if v == '!' else 'and', item())
        if (k, v) == ('op', '('):
            x = alt()
            if i >= len(toks) or toks[i] != ('op', ')'):
                raise GrammarError(f'{name}: a bracket is not closed')
            i += 1
        elif k == 'op':
            raise GrammarError(f'{name}: "{v}" cannot stand here')
        elif k == 'ref':
            x = ('mark', v) if v in MARKS else ('end',) if v == 'END' else ('ref', v)
        else:
            x = (k, v)
        while i < len(toks) and toks[i] in (('op', '?'), ('op', '*'), ('op', '+')):
            x = ({'?': 'opt', '*': 'star', '+': 'plus'}[toks[i][1]], x); i += 1
        return x

    name = 'the grammar'
    while i < len(toks):
        if toks[i][0] != 'rule':
            raise GrammarError(f'{name}: "{toks[i][1]}" cannot stand here')
        name, label = toks[i][1], None
        i += 1
        if i < len(toks) and toks[i][0] == 'lit':
            label = toks[i][1]; i += 1
        if i >= len(toks) or toks[i] != ('op', '='):
            raise GrammarError(f'{name}: write {name} = …')
        i += 1
        if name in rules:
            raise GrammarError(f'two rules are called {name}')
        rules[name] = (label, alt())
    for n, (_, x) in rules.items():
        for r in refs(x):
            if r not in rules:
                raise GrammarError(f'{n} uses {r}, which is no rule')
    return rules, examples


def refs(x):
    if x[0] == 'ref':
        return [x[1]]
    return [r for y in x[1:] for z in (y if isinstance(y, list) else [y]) if isinstance(z, tuple) for r in refs(z)]


# ---------------------------------------------------------------- putting the lines together
def uncomment(raw):
    """the line without its comment: `#` starts one, but not inside a text between quotes (as fllc reads it)"""
    q = False
    lone = raw.count('"') % 2                             # a quote on its own (27" screen): no text to protect
    for i, ch in enumerate(raw):
        q ^= ch == '"' and not lone
        if ch == '#' and not q:
            return raw[:i].rstrip()
    return raw.rstrip()


def several(text):
    """the names of several words that this text defines (`Open item: …`) or takes (`Household: Open item`)"""
    out, sec = [], None
    for raw in text.split('\n'):
        line = uncomment(raw)
        if line[:1].strip():
            sec = line.split()[0]
        line = re.sub(r' +is +a +Person(?= *:)', '', line)       # `Open guest is a Person: …`: the name is what stands before it
        if sec == 'glossary':
            out += re.findall(r'^ +([A-Z][A-Za-z]*(?: [A-Za-z]+)+):', line)
        elif sec == 'uses':
            out += [w.strip() for w in line.partition(':')[2].split(',') if re.fullmatch(r'\s*[A-Z][A-Za-z]*( [A-Za-z]+)+\s*', w)]
        elif sec == 'increment':                             # also a term of the spec, where it is what changes
            out += re.findall(r'^ +(?:add term|(?:add|remove) (?:field|value|meaning) (?:to|from)|set) ([A-Z][A-Za-z]*(?: [A-Za-z]+)+)[:.]', line)
            out += re.findall(r'^ +retire ([A-Z][A-Za-z]*(?: [A-Za-z]+)+)$', line)
            out += re.findall(r'^ +(?:add|remove) published field (?:to|from) ([A-Z][A-Za-z]*(?: [A-Za-z]+)+):', line)
            out += re.findall(r'^ +(?:add|remove) published ([A-Z][A-Za-z]*(?: [A-Za-z]+)+) *(?:\(|$)', line)
            out += re.findall(r'^ +(?:add|remove) use of [A-Za-z0-9_.]+ *: *([A-Z][A-Za-z]*(?: [A-Za-z]+)+) *$', line)
    return out


def joined(said, word):
    """`Open item` as one word, but for what stands between quotes: that is text. In `set R1.then to "create Open item …"` it is a piece of the spec"""
    return re.sub(word, lambda m: m.group().replace(' ', '·'), said) if said[:1] != '"' else said


def layout(text, names=()):
    """the file as the grammar sees it: (text, [(line, column) of every character], [(line, column, message)])"""
    out, at, bad = [], [], []
    sec, group = None, []

    def put(mark, n, col, code):
        s = mark + code
        out.append(s)
        at.extend([(n, col)] * len(mark) + [(n, col + k) for k in range(len(code))])

    def flush():
        """the lines of one section: which starts an ITEM, which a LINE, and which goes on"""
        base = min((c for _, c, _ in group), default=0)
        i = 0
        while i < len(group):
            n, col, code = group[i]
            put(MARKS['ITEM'], n, col, code)
            i += 1
            if sec in FLAT:
                continue
            whole, sub = code, []
            deep = sec in DEEP or sec == 'increment' and re.match(r'add (command|term)\b', code)
            head = sec == 'commands' or sec == 'increment' and re.match(r'add command\b', code)
            while i < len(group) and head and whole.count('(') > whole.count(')'):       # the inputs run on
                put(' ', *group[i]); whole += group[i][2]; i += 1
            while i < len(group) and group[i][1] > base:
                sub.append(group[i]); i += 1
            under = min((c for _, c, _ in sub), default=0)
            for k, (n2, c2, code2) in enumerate(sub):
                put(MARKS['LINE'] if deep and (c2 == under or k == 0) else ' ', n2, c2, code2)
            if head and sub and sub[0][1] > under:
                n2 = next(n for n, c, _ in sub if c == under)
                bad.append((n2, under, 'the rules under a command start at the same depth: this line stands further to the left than the first one'))

    for n, raw in enumerate(text.split('\n')):
        line = uncomment(raw)
        if not line.strip():
            continue
        col = len(line) - len(line.lstrip(' '))
        if '\t' in line[:len(line) - len(line.lstrip())]:
            bad.append((n, 0, 'a tab at the start of a line: indent with spaces'))
        if col:
            group.append((n, col, line[col:]))
            continue
        flush(); group = []
        sec = line.split()[0]
        put(MARKS['SECTION'], n, 0, line)
    flush()
    at.append(at[-1] if at else (0, 0))
    flat = ''.join(out)
    for name in sorted(set(names) | set(several(text)), key=len, reverse=True):          # `Open item` is one word: Open·item
        word = r'\b' + name.replace(' ', '[ ]') + r'\b'
        flat = re.sub(r'(?<=\n•)set [^\n]*|"[^"\n]*"|' + word, lambda m: joined(m.group(), word), flat)
    return flat, at, bad


# ---------------------------------------------------------------- following the grammar
class Node:
    """what a rule read: its name, from where to where, and the rules it read inside"""
    __slots__ = ('rule', 'start', 'end', 'kids')

    def __init__(self, rule, start, end, kids):
        self.rule, self.start, self.end, self.kids = rule, start, end, kids


class Grammar:
    def __init__(self, text=None):
        if text is None:
            with open(GRAMMAR, encoding='utf-8') as f:
                text = f.read()
        self.rules, self.examples = read_grammar(text)
        self.code = {n: self._compile(x) for n, (_, x) in self.rules.items()}

    # Every compiled piece is a function (position) -> position after it, or -1. It adds what it read to self.kids. The first
    # way of an `|` that fits is taken for good, and a repeat takes all it can: the grammar can be read in one way only.
    def _compile(self, x):
        kind = x[0]
        if kind == 'ref':
            return lambda p, n=x[1]: self._rule(n, p)
        if kind in ('lit', 're'):
            word = kind == 'lit' and re.match(r'\w', x[1][-1:])
            find = re.compile(' *(?:' + ((r'(?<![)\]])' if word else '') + re.escape(x[1]) + (r'(?![A-Za-z0-9_·(\[-])' if word else '') if kind == 'lit' else x[1]) + ')').match
            says = f'"{x[1]}"' if kind == 'lit' else 'other text'

            def token(p):
                m = find(self.s, p)
                if m:
                    return m.end()
                self._miss(p, says)
                return -1
            return token
        if kind == 'mark':
            says = {'SECTION': 'a new section', 'ITEM': 'a new line', 'LINE': 'a new line under it'}[x[1]]

            def mark(p):
                if self.s.startswith(MARKS[x[1]], p):
                    return p + 2
                self._miss(p, says)
                return -1
            return mark
        if kind == 'end':
            def end(p):
                if p == len(self.s):
                    return p
                self._miss(p, 'the end')
                return -1
            return end
        if kind == 'seq':
            parts = [self._compile(y) for y in x[1]]

            def seq(p):
                for f in parts:
                    p = f(p)
                    if p < 0:
                        return -1
                return p
            return seq
        if kind == 'alt':
            ways = [self._compile(y) for y in x[1]]

            def alt(p):
                had = len(self.kids)
                for f in ways:
                    q = f(p)
                    if q >= 0:
                        return q
                    del self.kids[had:]
                return -1
            return alt
        f = self._compile(x[1])
        if kind in ('and', 'not'):
            def look(p):
                had, far, exp = len(self.kids), self.far, self.exp
                self.far, self.exp = len(self.s) + 1, set()             # looking ahead is no attempt to read
                q = f(p)
                del self.kids[had:]
                self.far, self.exp = far, exp
                return p if (q >= 0) == (kind == 'and') else -1
            return look

        def many(p):
            n = 0
            while True:
                had = len(self.kids)
                q = f(p)
                if q < 0:
                    del self.kids[had:]
                    return -1 if kind == 'plus' and not n else p
                if q == p or kind == 'opt':
                    return q
                p, n = q, n + 1
        return many

    def _miss(self, p, what):
        while p < len(self.s) and self.s[p] == ' ':
            p += 1
        if p > self.far:
            self.far, self.exp = p, {what}
        elif p == self.far:
            self.exp.add(what)

    def _rule(self, name, p):
        got = self.memo.get((name, p))
        if got is None:
            kids, far, exp = self.kids, self.far, self.exp
            self.kids, self.far, self.exp = [], -1, set()
            q = self.code[name](p)
            label, start = self.rules[name][0], p
            while start < len(self.s) and self.s[start] == ' ':
                start += 1
            if label and q < 0 and self.far <= start:                    # nothing of it was there: say its own words
                self.far, self.exp = start, {label}
            got = self.memo[name, p] = (q, Node(name, start, q, self.kids) if q >= 0 else None, self.far, self.exp)
            self.kids, self.far, self.exp = kids, far, exp
        q, node, far, exp = got
        if far > self.far:
            self.far, self.exp = far, set(exp)
        elif far == self.far:
            self.exp |= exp
        if node:
            self.kids.append(node)
        return q

    def read(self, s, rule):
        """(the tree, None) or (None, (position, [what could stand there]))"""
        self.s, self.memo, self.kids, self.far, self.exp = s, {}, [], -1, set()
        q = self._rule(rule, 0)
        if q >= 0 and s[q:].strip(' ') == '':
            return self.kids[0], None
        if q >= 0:
            self._miss(q, 'the end')
        return None, (self.far, sorted(self.exp))

    # ------------------------------------------------------------ a whole file
    def check(self, text, names=(), most=20):
        """[(line, column, message)], counted from 1; empty when the text is a spec or a story"""
        return self.parse(text, names, most)[2]

    def parse(self, text, names=(), most=20):
        """(the tree, the text it is about, [(line, column, message)]). After a mistake the line it stands in is left out and the
        reading goes on, so one call finds more than one; the tree is of what is left, or None when nothing could be read."""
        s, at, bad = layout(text, names)
        found = [(n + 1, c + 1, m) for n, c, m in bad]
        start = 'Story' if s.startswith(MARKS['SECTION'] + 'increment') else 'Spec'
        if re.search(r'\n§rules(?![^\n ])', s):
            n = next(i for i, l in enumerate(text.split('\n')) if re.match(r'rules\b', l))
            return None, s, [(n + 1, 1, 'a section "rules" is the notation v0.3: write every rule under its command (language-v0.4.md, section 2: fll guide language 2)')]
        tree = None
        while len(found) < most:
            tree, err = self.read(s, start)
            if tree:
                break
            p, exp = err
            n, c = at[min(p, len(at) - 1)]
            here = s[p:].split('\n')[0].strip()
            if p and (p == len(s) or s[p] == '\n') and s[:p].strip():        # the line stops too early: point behind its last character
                n, c = at[p - 1]; c += 1
            a = max(s.rfind('\n', 0, p), 0)                                    # the line: from its mark to the next one
            line = s[a:].lstrip('\n§•› ').split('\n')[0]
            found.append((n + 1, c + 1, message(here.replace('·', ' '), exp, line)))
            to = {'§': '§', '•': '§•'}.get(s[a + 1:a + 2], '§•›')                    # a section or an item goes with its lines
            b = min((i for m in to if (i := s.find('\n' + m, a + 1)) >= 0), default=len(s))
            if a == 0:
                break                                                       # the first line itself: nothing to go on from
            s, at = s[:a] + s[b:], at[:a] + at[b:]
        return tree, s, sorted(set(found))


# a sentence can nearly always go on with one of these; they are only named when nothing else could stand there
SUMS = ('"("', '".."', '+ or -', '× ÷ or mod')
GOES_ON = SUMS + ('"has"', '"in"', '"is"', '"overlaps"', 'a comparison (= ≠ < ≤ > ≥)', '"and"', '"or"')

STUCK = '[-'
# lines of a story as they were written before, and what to write now
WAS = ((r'add rule (?!to\b)', 'a rule is added under its command: write `add rule to <command>: requires … else <reason> [R1]` '
                              '(or `refuses … as <reason>`, `then …`)'),
       (r'set \w+ ?\. ?rank to "?invariant\b', 'the rank "invariant" is written "integrity"'),
       (r'set \w+ ?\. ?does\b', 'the effects of a rule are its field `then`'))


def message(here, exp, line=''):
    for was, now in WAS:
        if re.match(was, line):
            return now
    exp = [e for e in exp if e != 'other text'] or exp
    if here[:1] == '"' and here.count('"') == 1:
        return 'this quote is not closed: a text ends with " on the same line'
    rank = re.match(r'(?:\[(\w+) )?(invariant|functional)\b', here)
    if rank and any(e.startswith('the id of the rule' if rank.group(1) else 'a rank (') for e in exp):
        return ('the rank "invariant" is written "integrity"' if rank.group(2) == 'invariant' else
                f'a rule without a rank is functional: write [{rank.group(1)}]')
    glued = re.match(r'(\w+)\(', here)
    if glued and f'"{glued.group(1)}"' in exp:
        return f'a space is missing between "{glued.group(1)}" and the bracket'
    first = re.match(r'\w+', here)
    if first and f'"{first.group()}"' in exp:                                 # the right word, but stuck to its neighbour
        after = here[first.end():first.end() + 1]
        return f'a space is missing {"behind" if after and after in STUCK else "before"} "{first.group()}"'
    signs = [e for e in exp if not e.startswith('a new') and e != 'the end']
    ends = [e for e in exp if e not in signs]
    signs = [e for e in signs if e not in GOES_ON] or [e for e in signs if e not in SUMS] or signs
    say = signs[:8] + (['…'] if len(signs) > 8 else []) + (['the end of the line'] if ends and here else ends[:1] if not signs else [])
    word = re.match(r'"[^"]*"|[\w.]+|\S', here)
    return (f'"{word.group()}" cannot stand here' if word else 'the line stops too early') + (f': expected {" or ".join(say)}' if say else '')


_THE = None


def the():
    """the grammar of FLL, read once"""
    global _THE
    _THE = _THE or Grammar()
    return _THE


def check(text, names=()):
    return the().check(text, names)


def parse(text, names=()):
    return the().parse(text, names)


def show(text, path, found):
    lines = text.split('\n')
    for n, c, m in found:
        print(f'{path}:{n}:{c}: {m}\n    {lines[n - 1]}\n    {" " * (c - 1)}^')


def tree(node, s, depth=0):
    text = re.sub(r'\n[§•›]', ' / ', s[node.start:node.end]).replace('·', ' ').strip(' /')
    print('  ' * depth + f'{node.rule}: {text[:100]}{"…" if len(text) > 100 else ""}')
    for k in node.kids:
        tree(k, s, depth + 1)


def main(argv):
    names = ()
    if '--spec' in argv:
        i = argv.index('--spec')
        with open(argv[i + 1], encoding='utf-8') as f:
            names = several(f.read())
        argv = argv[:i] + argv[i + 2:]
    if argv[:1] == ['--rule'] and len(argv) == 3:
        if argv[1] not in the().rules:
            print(f'no rule {argv[1]}: ' + ', '.join(the().rules)); return 2
        node, err = the().read(argv[2], argv[1])
        if node:
            tree(node, argv[2]); return 0
        show(argv[2], argv[1], [(1, err[0] + 1, message(argv[2][err[0]:], err[1]))]); return 1
    trees = '--tree' in argv
    files = [a for a in argv if a != '--tree']
    if not files or any(f.startswith('--') for f in files):
        ends.usage(__doc__)
    wrong = 0
    for path in files:
        with open(path, encoding='utf-8') as f:
            text = f.read()
        found = check(text, names)
        wrong += bool(found)
        show(text, path, found)
        if not found and trees:
            s = layout(text, names)[0]
            tree(the().read(s, 'Story' if s.startswith('\n§increment') else 'Spec')[0], s)
    print(f'{len(files) - wrong} of {len(files)} well-formed FLL')
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
