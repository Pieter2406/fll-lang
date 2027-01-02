#!/usr/bin/env python3
"""Checks a spec and says in plain words what is wrong with it, where, and what to do about it. This is `fll check`.

Usage: python3 plainly.py app.fll [more.fll …]
       python3 plainly.py --strict app.fll     ends with 1 also when something is not proved
       python3 plainly.py --all app.fll        every proof and every note, one on a line, as fllc.py writes them

First the outcome, then each thing to mend: what is wrong, the lines it is about, and a case in which it goes wrong. A mistake that may only
be there because of another one is told after that one. Ends with 1 when there is something to mend.
fllc.py does the proving; this file only tells what it found.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc
from core import ends as ending, proved
from core.hints import mend
from lives import Lives

WIDE = 118
# what to do about each kind of finding, by its code
DO = {
    'P0': 'let the statement speak of things that exist (`every …`, `no …`), or make it a rule of a command',
    'P1': 'take away the rule that refuses everything, or the effect that says otherwise',
    'P2': 'take the rule out, or mend its condition: as it stands it never refuses anything',
    'P3': 'let {cmd} refuse this case (`requires … else …`), or change {inv} when it asks too much',
    'P4': 'give the rules that it leans on the same rank, for example `[R1 integrity]`, or give the statement a lower one',
    'P6': 'take away `fixed`, or the effect that changes the field',
    'P7': 'let the command refuse that case first',
    'P8': 'put back what is named here in the command that undoes it, or take away `undone by`',
    'S5': 'give one of the two another id',
    'U3': 'give the exception the same rank or a higher one',
}
# what the checker says in its own words, and how it is told here
WORDS = [
    (r'can never be accepted \(the reject rules cover every case: (\w+)\)', r'can never be accepted (\1 alone refuses everything)'),
    (r'can never be accepted \(the reject rules cover every case: (.*), (\w+)\)', r'can never be accepted (\1 and \2 together refuse everything)'),
    (r' not proved for (\S+): it depends on .*?\(.*keep it tested\)$',
     r' is not proved for \1: it leans on a count, a sum or a function that the checker does not work out, so only a test can show it'),
    (r'^(\S+) judged VIOLATED by ([^:]+): ', r'\1 does not hold, says the AI that judged it (\2): '),
    (r'^(\S+): the judge cannot tell \((.*?)[.;]?\); a person decides$', r'\1: the AI that judged it cannot tell, so a person decides. It says: \2 …'),
    (r'^the solver could not decide (\d+) questions?, for this computer was too slow: .*', r'this computer was too slow to answer \1 of the questions. The same spec may get a better answer with less beside it'),
    (r'the solver could not decide', 'the checker found no answer in time'),
    (r'^(\S+): the roles after "by" cover every Person, so nobody is forbidden$', r'anybody may do \1: the kinds of people behind `by` are everybody'),
    (r'^may be left out, because the field of that name is optional: (.*)\. Must it be sent\?.*$',
     r'may be left out, because the field of that name is optional: \1. Must one be there? Write its kind behind it, like `due date`'),
]
# notes that only say what is left to somebody else, and how they are told together
LEFT = {'J1': 'for a person or an AI to judge: fll judge', 'Q1': 'about later moments, tried by `quint/`', 'O3': 'for the builder to show in the code'}


def fold(text, first, rest):
    """text on lines of at most WIDE characters"""
    out, line = [], first
    for word in text.split(' '):
        if len(line) + len(word) > WIDE and line.strip() and line != rest:
            out.append(line.rstrip())
            line = rest
        line += word + ' '
    return '\n'.join(out + [line.rstrip()])


def undecided(msg):
    """is this warning about something that the checker tried to prove and could not decide?"""
    return 'the solver could not decide' in msg or bool(re.search(r' not proved for \S+: ', msg)) or is_open(msg)


def is_open(msg):
    """is this a judgment that is not there, or that was about another text?"""
    return ': the judge cannot tell (' in msg or msg.endswith('judge it again')


def names(words, most=10):
    """a list, and only its first ones when it is long"""
    words = list(words)
    return ', '.join(words) if len(words) <= most + 2 else f'{", ".join(words[:most])} and {len(words) - most} more'


class Places:
    """where the rules, commands and words of a spec stand in its text"""
    def __init__(self, text, spec):
        self.lines = text.split('\n')
        self.code = [fllc.uncomment(l) for l in self.lines]
        self.ids = {r['id'] for r in spec.rules + spec.undone} | {x['id'] for x in spec.invariants + spec.promises + spec.axioms}
        self.commands, self.words = set(spec.commands), set(spec.terms)

    def find(self, pattern, flags=0):
        return next((i for i, l in enumerate(self.code) if re.search(pattern, l, flags)), None)

    def rule(self, id):
        """(number of its first line, its text on one line)"""
        end = self.find(rf'\[{re.escape(id)}(?: \w+)?\]\s*$')
        if end is not None:
            at = end
            while at and not re.match(r'\s+(?:requires|refuses|then|undone|apply)\b', self.code[at]):
                at -= 1
        else:
            at = self.find(rf'^\s+{re.escape(id)}\b(?!\()')
            if at is None:
                return None
            end, deep = at, len(self.code[at]) - len(self.code[at].lstrip())
            while end + 1 < len(self.code) and self.code[end + 1].strip() and len(self.code[end + 1]) - len(self.code[end + 1].lstrip()) > deep:
                end += 1
        return at + 1, ' '.join(' '.join(self.code[at:end + 1]).split())

    def named(self, msg):
        """the places a message speaks of: [(line number, text)], at most four"""
        out = []
        for word in re.findall(r'[\w-]+', msg):
            if word in self.ids:
                got = self.rule(word)
            elif word in self.commands:
                at = self.find(rf'^\s+{re.escape(word)}\s*\(')
                got = at is not None and (at + 1, ' '.join(self.code[at].split()))
            else:
                got = None
            if got and got not in out:
                out.append(got)
        if not out:
            for word in re.findall(r'"([A-Z][\w ]*)"|\b([A-Z]\w*)', msg):
                word = word[0] or word[1]
                at = self.find(rf'^\s+{re.escape(word)}\s*(?::|is a Person)') if word in self.words else None
                if at is not None and (at + 1, ' '.join(self.code[at].split())) not in out:
                    out.append((at + 1, ' '.join(self.code[at].split())))
        exact = [x for x in out if any(self.rule(w) == x for w in re.findall(r'\w+', msg) if w in self.ids)]
        return (exact if exact and re.match(r'\w+: \w+: ', msg) else out)[:4]           # a mistake in one line: the line, and not its command too


def plain(msg, spec):
    m = re.match(r'([NTI]0)\.([\w ]+)\.(\w+)', msg)                             # what the checker itself holds a spec to has no line in it
    if m:
        kind, T, f = m.groups()
        d = spec.records[T]['fields'][f]
        what = (f'no {T} is inside itself' if kind == 'T0' else f'{T}.{f} always points at a {d.get("T")} that is there' if kind == 'I0' else
                f'{T}.{f} never ends before it starts' if d['k'] == 'period' else f'{T}.{f} is never below 0')
        rest = re.sub(r': it can (?:give|bring) .*; reject that case', '', msg[m.end():])
        msg = f'"{what}"' + rest
    for was, now in WORDS:
        msg = re.sub(was, now, msg)
    return msg


def case_of(msg, spec):
    """(what is wrong, [(when, what)] of the case that shows it)"""
    head, sep, case = msg.partition('counterexample with ')
    if not sep:
        return plain(msg, spec), []
    head, _, hint = head.strip(' :;(').partition(': ')
    if hint and not re.fullmatch(r'\w+', head):                          # "I1 can be broken by book: it can give …; reject that case"
        head += ': ' + hint
    asked, *parts = re.split(r'; (?=settings: |before: |then: |then \w+\(|it no longer holds for )', case)
    out = {'asked': '' if asked == 'no inputs' else re.sub(r'(^|, )(\w+)=', r'\1\2 ', asked)}
    for p in parts:
        undo = re.match(r'then (\w+\(.*?\)(?: by [\w ]+)?) at \S+?(?:: (.*))?$', p)
        if undo:
            out['undone'], out['so'] = undo.group(1), undo.group(2) or ''
        elif p.startswith('it no longer holds'):
            out['so'] = p
        else:
            word, _, what = p.partition(': ')
            out[word] = what
    out = {w: re.sub(r'\[(-?\d+), (-?\d+)\)', r'\1 to \2', what) for w, what in out.items()}      # a period: 5 to 8
    return plain(head, spec), [(w, out[w]) for w in ('settings', 'before', 'asked', 'then', 'undone', 'so') if out.get(w)]


class Report:
    """one spec, told"""
    def __init__(self, path, text, spec):
        self.path, self.spec, self.text = path, spec, text
        self.at, self.lives = Places(text, spec), None
        self.by = {level: [f for f in spec.findings if f[0] == level] for level in ('error', 'warn', 'ok', 'info')}

    def commands_in(self, msg):
        return [c for c in self.spec.commands if re.search(rf'(?<![\w-]){re.escape(c)}(?![\w-])', msg.partition('counterexample')[0])]

    def unread(self):
        """the commands with a rule that could not be read: what a proof says of them can come from that"""
        bad = set()
        for _, code, msg in self.by['error']:
            if code in ('T1', 'T3', 'T4', 'SY', 'S1', 'S2'):
                word = msg.split(':')[0]
                bad |= {word} & set(self.spec.commands) | {r['cmd'] for r in self.spec.rules if r['id'] == word}
        return bad

    def lines(self):
        first, later, unread = [], [], self.unread()
        for f in self.by['error']:
            follows = f[1][0] == 'P' and unread & set(self.commands_in(f[2]))
            (later if follows else first).append(f)
        n, many = len(first), lambda n: 'one thing is' if n == 1 else f'{n} things are'
        unsure, decide = len([f for f in self.unsure() if not is_open(f[2])]), len([f for f in self.unsure() if is_open(f[2])])
        loose = ' and '.join([f'{many(unsure)} not proved'] * bool(unsure) + [f'{many(decide)} for a person to decide'] * bool(decide))
        if n:
            yield f'✗ {self.path}: {"one thing" if n == 1 else f"{n} things"} to mend' + f', and {loose}' * bool(loose)
        elif loose:
            yield f'? {self.path}: no mistakes found, but {loose}'
        else:
            yield f'✓ {self.path}: no mistakes found'
        for i, (_, code, msg) in enumerate(first, 1):
            yield ''
            yield from self.mistake(f'{i}. ' if n > 1 else '', code, msg)
        if later:
            yield ''
            yield 'Look at these again after that. They are about a command with a rule that could not be read:'
            for _, code, msg in later:
                yield fold(f'{case_of(msg, self.spec)[0]}  ({code})', '  - ', '    ')
        yield from self.rest(n)

    def mistake(self, number, code, msg):
        head, case = case_of(msg, self.spec)
        yield fold(f'{head}  ({code})', number, ' ' * len(number))
        for line, text in self.at.named(head):
            yield fold(text, f'     line {line}: ', ' ' * 14)
        if case:
            yield '   For example'
            for word, what in case:
                yield fold(what, f'     {word + ":":10}', ' ' * 15)
        said, never = list(self.lacks(msg)) if code == 'P3' else [], self.never(msg)
        life = self.steps(msg) if code == 'P3' and not never else None
        if life:
            said = []                                          # it goes wrong as the spec is now: that comes first
            yield '   It can really come about. From the first day on:'
            for number, step in life:
                yield fold(step, f'     {number}. ' if number else '     ', '        ' if number else '     ')
        if said:
            yield from said
        elif code == 'P3' and (empty := self.unset(msg)):
            cmd, T, fields = empty
            yield fold(f'say what {names([f"“{f}”" for f, _ in fields])} of the new {T} {"is" if len(fields) == 1 else "are"}, where {cmd} makes it: `create {T} … with …, {", ".join(f"{f} = {v}" for f, v in fields)}`. '
                       'Now nobody says it, so it can be anything', '   What to do: ', '     ')
        elif code == 'P3' and head.startswith('"'):
            yield f'   What to do: let {self.commands_in(head)[-1]} refuse this case (`requires … else …`)'
        elif code == 'P1' and 'refuse' in head and 'can never be accepted' in head and self.at.named(head)[1:]:
            yield '   What to do: mend one of the rules named here, or take it out'
        elif code in DO:
            cmd = (self.commands_in(head) or ['the command'])[-1]
            yield fold(DO[code].format(cmd=cmd, inv=head.split(' ')[0]), '   What to do: ', '     ')
        if code == 'P3' and case and not said and not life:
            yield fold(('' if life is None else 'No steps that lead to it were found, and that is no proof that there are none. ') + 'Can what stood there before never come about? Then say what always holds instead, as a line under `invariants`', '     ', '     ')

    def unset(self, msg):
        """(the command, the kind of thing that it makes, [(a field that it does not fill in and that this guarantee speaks of, what it could be)])"""
        m = re.match(r'(\S+) can be broken by (\w+)', msg)
        says = m and next((i['text'] for i in self.spec.invariants if i['id'] == m[1]), '')
        def about(T, f):                                       # of such a thing itself, by the name that the guarantee gives it: of the other fields with this name nothing is asked
            return any(re.search(rf'\b{x}\.{f}\b', says) for m in re.finditer(rf'\b{T} ([a-z]\w*)(?:, ([a-z]\w*))?', says) for x in m.groups() if x)
        got = [g for _, code, w in self.by['warn'] if code == 'G4' and (g := re.match(r'(\w+): a new (.+) gets no (\w+) ', w)) and g[1] == m[2] and about(g[2], g[3])] if says else []
        if got:
            T = got[0][2]
            kind = self.spec.records[T]['fields']
            return m[2], T, [(g[3], 'none' if kind[g[3]].get('opt') else '…') for g in got if g[2] == T]

    def steps(self, msg):
        """what somebody does, one after the other, until this guarantee is broken: [(number or None, line)]; None when nothing was tried"""
        m = re.match(r'(\S+) can be broken by (\w+)', msg)
        if not m or self.unread():
            return None
        self.lives = self.lives or Lives(self.text, self.path)
        return self.lives.steps(m[1], m[2]) or [] if m[1] in self.lives.text else None

    def never(self, msg):
        """is it proved that this case cannot come about?"""
        m = re.match(r'(\S+) can be broken by (\w+)', msg)
        return bool(m) and self.spec.lacking.get((m[1], m[2]), {}).get('never', False)

    def lacks(self, msg):
        """what to do when the case can never come about: the statement that says so"""
        m = re.match(r'(\S+) can be broken by (\w+)', msg)
        g = m and self.spec.lacking.get((m[1], m[2]))
        if not g:
            return
        yield '   What to do: ' + ('this case can never come about, but nothing says so yet' if g['never'] else 'mend the other things first. When they hold, one line is still missing here')
        yield '     Add this line under `invariants`:'
        yield f'       {g["line"]}'
        name = plain(msg, self.spec).split(' can be broken')[0]
        yield fold(('' if g['never'] else 'Then, ') + f'{"With" if g["never"] else "with"} that line {name} is proved, and every action keeps to it.' + (f' Give {" and ".join(g["raise"])} the rank {g["rank"]} too, for that proof leans on '
                   f'{"them" if g["raise"][1:] else "it"}.' if g['raise'] else ''), '     ', '     ')

    def unsure(self):
        """what the checker tried to prove and could not decide: no mistake, and no advice either"""
        return [f for f in self.by['warn'] if undecided(f[2])]

    def rest(self, wrong):
        """what is worth a look, what was proved, and what nothing here proves"""
        unsure = self.unsure()
        for title, those in (('Not proved here, so a test of your app has to watch it:', [f for f in unsure if not is_open(f[2])]),
                             ('For a person or an AI to decide:', [f for f in unsure if is_open(f[2])]), ('Worth a look, not wrong:', [f for f in self.by['warn'] if f not in unsure])):
            if those:
                yield ''
                yield title
            for _, code, msg in those:
                yield fold(f'{case_of(msg, self.spec)[0]}  ({code})', '  - ', '    ')
        proved = list(self.proved())
        if proved:
            yield ''
            yield 'Proved for everything that can happen, not only for examples:'
            yield from (fold(p, '  - ', '    ') for p in proved)
        left = list(self.left())
        if left:
            yield ''
            yield 'Not proved:'
            yield from (fold(p, '  - ', '    ') for p in left)
        good = [plain(m, self.spec) for _, code, m in self.by['info'] if code in ('S8', 'P2')]
        if good:
            yield ''
            yield 'Good to know:'
            yield from (fold(p, '  - ', '    ') for p in good)
        yield ''
        yield f'Every proof and every note: fll check --all {self.path}'

    def proved(self):
        kept, done, fixed, refuses, unread = {}, [], set(), False, self.unread()
        for _, code, msg in self.by['ok']:
            if code == 'P3' and (m := re.match(r'(\S+) is kept by (\S+)', msg)):
                kept.setdefault(m.group(1), set()).add(m.group(2))
            elif code == 'P1' and msg.split(':')[0] not in unread:
                done.append(msg.split(':')[0])
            elif code == 'P6':
                fixed.add(msg.split(' ')[0])
            elif code == 'P2':
                refuses = True
        broken = {re.split(r'[ :]', m)[0] for level in ('error', 'warn') for _, code, m in self.by[level] if code in ('P0', 'P3', 'P4', 'P6')}
        fixed -= broken
        dead = any(code == 'P2' for level in ('error', 'warn') for _, code, _ in self.by[level])
        own = {i['id'] for i in self.spec.invariants}
        good = [i for i in kept if i in own and i not in broken]
        if good and not unread:
            yield f'{names(good)} always hold{"s" * (len(good) == 1)}, whatever people do'
        if fixed and not unread:
            yield f'{names(sorted(fixed))} never change{"s" * (len(fixed) == 1)}'
        if done:
            yield f'{names(done)} can be done' + ', and every reason to refuse can happen' * (refuses and not dead and not unread)

    def left(self):
        if unread := self.unread():
            yield f'Not known until {names(sorted(unread))} can be read: whether the statements stay true, and which fields keep their value'
        for code, what in LEFT.items():
            ids = [m.split(' ')[0] for _, c, m in self.by['info'] if c == code]
            if ids:
                yield f'{names(ids)}: {what}'
        line = fllc.said_only(self.spec, self.text)
        loose = re.search(r'of \d+ answers .*', line or '')
        if loose:
            yield loose.group()


def syntax(path, text, wrong):
    wrong, lines = mend(wrong, text), text.split('\n')
    n = len({w[0] for w in wrong})
    yield f'✗ {path}: {"one line is" if n == 1 else f"{n} lines are"} not written as FLL, so nothing was proved yet'
    for i, (line, column, msg, advice) in enumerate(wrong, 1):
        number, raw = f'{i}. ' if len(wrong) > 1 else '', lines[line - 1].replace('\t', ' ')
        deep = len(raw) - len(raw.lstrip())
        yield ''
        yield fold(f'line {line}: {advice or msg}', number, ' ' * len(number))
        yield '     ' + raw.strip()
        yield ' ' * (5 + max(column - 1 - deep, 0)) + '^'
    yield ''
    yield 'How every line is written: fll guide language 2; one whole spec: fll guide example'


def tell(path, strict=False):
    """one spec, told. Gives the number to end with"""
    try:
        text, spec = fllc.prove(path)
    except fllc.Unread as e:
        print('\n'.join(syntax(path, e.text, e.wrong)) if e.wrong else f'✗ {e}')
        return e.ends
    told = Report(path, text, spec)
    print('\n'.join(told.lines()))
    return 1 if told.by['error'] or strict and told.unsure() else 0


def main(argv):
    paths, strict = [a for a in argv if a not in ('--all', '--strict')], '--strict' in argv
    if not paths or strict and '--all' in argv or any(p.startswith('-') for p in paths):
        ending.usage(__doc__)
    proved.use()
    ends = 0
    for i, path in enumerate(paths):
        if '--all' in argv:
            sys.argv = ['fllc.py', path]
            ends = max(ends, fllc.main())
            continue
        print('\n' * (i > 0), end='')
        ends = max(ends, tell(path, strict))
    return ends


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
