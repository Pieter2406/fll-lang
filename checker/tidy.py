#!/usr/bin/env python3
"""Lays a spec out neatly and changes nothing that it says. This is `fll tidy`.

Usage: python3 tidy.py app.fll [more.fll …]        writes the file again, when there is something to put straight
       python3 tidy.py --look app.fll              only says so, and ends with 1 when there is

What it does: a section at the edge, its lines 2 deep, the rules of a command 4 deep, and what goes on over more lines a bit deeper; the ids of
the rules under each other; `≤ ≥ ≠ × ÷` for `<= >= != * /`; one empty line between sections and commands; spaces for tabs.
It never breaks or joins a line. Before it writes, it reads both texts and compares what they say, and every remark behind a `#`.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, grammar, increments, snapshot
from core import ends
from core.whole import alone, put
from reader import SIGNS, outside_quotes

AT = 77                          # the place of an id: that of `fll new` and of the examples
PROSE = ('axioms', 'promises', 'obligations', 'queries', 'terms')      # sentences: they stay to the letter
ID = re.compile(r'\s*(\[[A-Za-z]\w*(?: \w+)?\])$')


def split(line):
    """(how deep it stands, what it says, the remark behind it)"""
    code = grammar.uncomment(line)
    return len(code) - len(code.lstrip()) if code.strip() else len(line) - len(line.lstrip()), code.strip(), line[len(code):].strip() if code.strip() else line.strip()


def written(code):
    return outside_quotes(code, lambda x: re.sub(r'<=|>=|!=|(?<= )[*/](?= )', lambda m: SIGNS[m.group()], x))


def gap(line):
    """what stands between a line and the remark behind it: that may be there to put the remarks under each other"""
    code = grammar.uncomment(line)
    return ' ' * max(len(line[len(code):]) - len(line[len(code):].lstrip()), 2) if code.strip() else ''


def signs(section, code):
    """`<=` as `≤`, where a condition or a sum can stand; a sentence stays as it is"""
    if section in ('commands', 'invariants') or ' means ' in code or section == 'settings' and code.startswith('where '):
        return written(code)
    return code


def sections(lines):
    """[(its first line or None, [its other lines])]"""
    out = [(None, [])]
    for line in lines:
        deep, code, remark = split(line)
        if code and not deep:
            out.append((line, []))
        else:
            out[-1][1].append(line)
    return out


def depths(name, group):
    """how deep each of these lines (depth, code) must stand: 2 for a thing of the section, 4 for a line under it"""
    base, out, i = min((d for d, _ in group), default=0), [], 0
    while i < len(group):
        out.append(2)
        whole, i = group[i][1], i + 1
        if name in grammar.FLAT:
            continue
        while i < len(group) and name == 'commands' and whole.count('(') > whole.count(')'):       # the inputs run on
            out.append(max(4, 2 + group[i][0] - base)); whole += group[i][1]; i += 1
        sub = []
        while i < len(group) and group[i][0] > base:
            sub.append(group[i][0]); i += 1
        under = min(sub, default=0)
        for k, d in enumerate(sub):
            line = name in grammar.DEEP and (d == under or k == 0)
            out.append(4 if line else max(6, 4 + d - under) if name in grammar.DEEP else 2 + d - base)
    return out


def ids(rows):
    """the ids of the rules under each other, at AT; behind a longer line two spaces. rows: [[depth, code, remark, gap]], changed in place"""
    for r in rows:
        m = ID.search(r[1])
        if m and m.start():
            text = r[1][:m.start()]
            r[1], r[3] = text + ' ' * max(AT - r[0] - len(text), 2) + m.group(1), '  '


def untab(text):
    """spaces for tabs, except in a quoted text: there a tab is part of what it says"""
    out = []
    for line in text.split('\n'):
        code, got, quoted = len(grammar.uncomment(line)), '', False
        for i, c in enumerate(line):
            quoted ^= c == '"' and i < code
            got += ' ' * (4 - len(got) % 4) if c == '\t' and not quoted else c
        out.append(got)
    return '\n'.join(out)


def tidy(text):
    out = []
    for first, rest in sections(untab(text).split('\n')):
        name = first.split()[0] if first else None
        rows = [[*split(l), gap(l)] for l in rest]
        code = [r for r in rows if r[1]]
        for r, deep in zip(code, depths(name, [(r[0], r[1]) for r in code]) if first else [r[0] for r in code]):
            r[0], r[1] = deep, signs(name, re.sub(r'\s+(\[[A-Za-z]\w*(?: \w+)?\])$', r' \1', r[1]))
        for i, r in enumerate(rows):                          # a remark on a line of its own stands as deep as what comes behind it
            if r[2] and not r[1]:
                r[0] = next((x[0] for x in rows[i:] if x[1]), 0 if r[0] == 0 else 2) if r[0] else 0
        if name == 'commands':
            starts = [i for i, r in enumerate(rows) if r[1] and r[0] == 2]
            ids(rows)
            for a in reversed(starts[1:]):                  # an empty line before each command, and before the remarks above it
                while rows[a - 1][2] and not rows[a - 1][1]:
                    a -= 1
                if rows[a - 1][1]:
                    rows.insert(a, [0, '', '', ''])
        if first:
            out += [''] * (name not in ('context', 'uses', 'publishes')) + [first.rstrip()]
        out += [(' ' * r[0] + r[1] + (r[3] + r[2] if r[2] else '')).rstrip() for r in rows]
    said = re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip('\n')
    return said + '\n'


def says(text, path):
    """everything a spec says, whatever signs its rules are written with, and its remarks in their order"""
    def same(x, key=''):
        if isinstance(x, dict):
            return {k: same(v, k) for k, v in x.items()}
        if isinstance(x, list):
            return [same(v, key) for v in x]
        return written(x) if isinstance(x, str) else x
    said = snapshot.snapshot(text, path)
    return {k: same(v) if k not in PROSE else v for k, v in said.items()}, [m for m in (split(l)[2] for l in text.split('\n')) if m]


def put_straight(path, look=False):
    """(what to tell, the number to end with)"""
    try:
        with open(path, encoding='utf-8', newline='') as f:
            raw = f.read()
        old = untab(raw.removeprefix('\ufeff').replace('\r\n', '\n'))
        new = tidy(old)
        if fllc.is_old(old) or not old.strip():
            return f'✗ {path} is no spec in the notation of now', 1
        if re.search(r'^\s*increment\b', re.sub(r'(?m)^\s*#.*$', '', old)):
            return f'✗ {path} is a story: only a spec is laid out', 1
        wrong = grammar.check(old)
        if wrong:
            return f'✗ {path}: line {wrong[0][0]} is not written as FLL, so it stays as it is. `fll check {path}` says how to write it', 1
        if new == raw:
            return f'✓ {path} is neat', 0
        if says(old, path) != says(new, path) or tidy(new) != new:
            return f'✗ {path} stays as it is: laid out otherwise it would not say the same. That is a fault in tidy.py, please report it', 2
        lines = sum(a != b for a, b in zip(raw.split('\n'), new.split('\n'))) + abs(raw.count('\n') - new.count('\n'))
        if look:
            return f'! {path} can be laid out more neatly: `fll tidy {path}`', 1
        put({path: new})
        more = '' if increments.spec_hash(old) == increments.spec_hash(new) else '. A story that is based on it names the version before: `fll increments hash` gives the new number'
        return f'✓ {path} is neat now: {lines} line{"s" * (lines != 1)} changed, and it says the same{more}', 0
    except (OSError, UnicodeDecodeError) as e:
        return f'✗ {ends.said(e) if isinstance(e, OSError) else path + ": it is no text (or not saved as UTF-8)"}', 2
    except fllc.SpecError as e:
        return f'✗ {path} stays as it is: {e}', 1


def main(argv):
    paths = [a for a in argv if a != '--look']
    if not paths or any(p.startswith('-') for p in paths):
        ends.usage(__doc__)
    code = 0
    for path in paths:
        with alone(path):
            text, end = put_straight(path, '--look' in argv)
        print(text)
        code = max(code, end)
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
