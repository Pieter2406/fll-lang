#!/usr/bin/env python3
"""`fll read` writes a whole spec out in plain English: nothing is left out, nothing reads like a program, and what says something
else reads otherwise (F8 in self/fll.fll). Run: python3 test_english.py"""
import glob, os, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import english, fllc, reader
from fll import cli

START = cli.START.format(name='Rooms', file='rooms.fll')
SPECS = [p for p in sorted(glob.glob(os.path.join(ROOT, 'examples', '*.fll')) + glob.glob(os.path.join(ROOT, 'self', '*.fll')))
         if not re.search(r'v0\.\d|\.next\.fll$', p)]                 # not what is written in an older notation, nor half a story

EVERY = '''context Rooms
uses Kernel.Templates, Kernel.Person
publishes Room(name)

glossary
  Room: a room.
    name text, state draft | note, up optional Room tree
  Desk: a desk.
    name text

settings
  admins [ann, bob], open_from 08:00

commands
  add_room(new Room id, name)
    requires actor in admins else no_admin                                   [A0 business]
    then create Room id with name, state draft, up = none                    [A1]
    undone when name = "x", by drop(room = new Room) within 10 minutes, leaving Room r with r.state is note, Room.name [A2]
  drop(known room)
    then room.state becomes note                                             [D1]
  hide(known room)
    then room.state becomes note                                             [H1]
  edit(known room, note text, up optional Room, size count, kind small | large, nick text trimmed)
    requires room.state is note else not_yet                                 [E1 integrity]
    requires note = nick and size > 2 else odd                               [E3]
    then room.name becomes note; room.up becomes up                          [E2]

axioms
  X1 business Rooms are clean. about Room, open_from

obligations
  Q1 integrity behaviour: An app keeps little.

queries
  board(room) gives the open rooms
  best(room) is described by axiom X1 with care
'''


def text_of(spec, only=()):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'a.fll')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(spec)
        return ' '.join(english.read(path, only).split())


OTHER = {'=': '≠', '≠': '=', '<': '≤', '≤': '<', '>': '≥', '≥': '>', '+': '-', '-': '+', '×': '÷', '÷': '×', 'mod': '÷',
         'every': 'some', 'some': 'every', 'no': 'some', 'no two': 'some'}


def changed(x):
    """every version of a condition with one small thing in it changed: a sign, `and`, `not`, a number, a name, a word"""
    if not isinstance(x, tuple) or len(x) < 2:                    # (one name alone, such as a variable that is called q, is no condition)
        return
    k = x[0]
    if k == 'or' and isinstance(x[1], tuple):
        ways = x[1]
        if len(ways) > 1:                                        # a or b -> a and b
            yield 'or', (tuple(t for w in ways for t in w),)
        for i, w in enumerate(ways):
            if len(w) > 1:                                      # a and b -> a or b; and without one of the two
                yield 'or', (*ways[:i], w[:1], w[1:], *ways[i + 1:])
                yield 'or', (*ways[:i], w[1:], *ways[i + 1:])
            for j, t in enumerate(w):
                yield 'or', (*ways[:i], (*w[:j], ('not', t), *w[j + 1:]), *ways[i + 1:])
                for t2 in changed(t):
                    yield 'or', (*ways[:i], (*w[:j], t2, *w[j + 1:]), *ways[i + 1:])
        return
    if k in ('cmp', 'sum2', 'q'):
        yield k, OTHER[x[1]], *x[2:]
    if k == 'num':
        yield k, x[1] + 1
    if k in ('cmp', 'range', 'sum2') and x[-1] != x[-2]:         # the two sides the other way round
        yield *x[:-2], x[-1], x[-2]
    if k == 'path':
        yield k, (*x[1][:-1], x[1][-1] + 'x')
        return
    if k == 'is':
        yield k, x[1], not x[2], x[3]
    for i, part in enumerate(x[1:], 1):
        if isinstance(part, tuple) and part and part[0] in ('or', 'cmp', 'q', 'path', 'num', 'sum2', 'call', 'count', 'sum', 'not', 'paren', 'range', 'neg', 'is'):
            for p in changed(part):
                yield *x[:i], p, *x[i + 1:]


def meaning(x):
    """without what makes no difference: double `not`, brackets around one thing, the order of `=`"""
    if not isinstance(x, tuple):
        return x
    x = tuple(meaning(y) for y in x)
    if x and x[0] == 'not' and x[1][0] == 'not':
        return x[1][1]
    if x and x[0] == 'paren' and len(x[1][1]) == 1 and len(x[1][1][0]) == 1:
        return x[1][1][0][0]
    if x and x[0] == 'not' and x[1][0] == 'is':
        return 'is', x[1][1], not x[1][2], x[1][3]
    if x and x[0] == 'not' and x[1][0] == 'q' and x[1][1] in ('no', 'some') and len(x[1][4]) == 1:
        return 'q', {'no': 'some', 'some': 'no'}[x[1][1]], *x[1][2:]
    if x and x[0] == 'not' and x[1][0] == 'q' and x[1][1] == 'no two':
        return 'q', 'some', *x[1][2:]
    if x and x[0] == 'path' and x[1] and x[1][-1] in ('id',):
        return x
    return x


class Reads(unittest.TestCase):
    def test_a_small_spec_as_a_person_reads_it(self):
        got = text_of(START)
        for words in ('- **Room**: a room that people can book. - name: a text - seats: a whole number',
                      'Who: anybody Given: the new booking, room, slot and people',
                      'the given people is at most the given room’s seats. Otherwise: “too small” (B2)',
                      'there is a booking for which that booking’s room is the given room and that booking’s slot overlaps the given slot. Then: “taken” (B3, fixed)',
                      'there is no such room. Then: “unknown room”',
                      'there is a new booking with the room, slot and people that were given, and its who is the person who does this (B4)',
                      'There are no two bookings “a” and “b” for which the room of booking “a” is the room of booking “b” and the slot of booking “a” overlaps the slot of booking “b” (I1, fixed)',
                      'For every booking: that booking’s people is at most the seats of that booking’s room (I2)'):
            self.assertIn(words, got)

    def test_nothing_is_left_out(self):
        self.assertGreater(len(SPECS), 4)
        for path in SPECS:
            with open(path, encoding='utf-8') as f:
                spec = fllc.Spec(f.read(), path)
            if any(code == 'SY' for _, code, _ in spec.findings):
                continue
            with self.subTest(os.path.relpath(path, ROOT)):
                got = english.read(path)
                flat = ' '.join(got.split())
                for r in [r for r in spec.rules + spec.undone if not r.get('tmpl')] + spec.invariants + spec.promises + spec.axioms:
                    if r.get('inherited'):
                        self.assertIn(r['id'], flat)
                    else:
                        self.assertRegex(flat, rf'\({re.escape(r["id"])}[,)]')
                for reason in {r['reason'] for r in spec.rules if r['kind'] == 'reject'}:
                    self.assertIn(f'“{english.low(reason)}”', flat)
                for word in [*spec.terms, *map(english.low, spec.settings)]:
                    self.assertIn(word, flat)
                for name, value in spec.values.items():
                    self.assertIn(f'{english.low(name)}: {value.strip("[]")}', flat)
                self.assertEqual(flat.count('### '), len(spec.commands))

    def test_every_other_word_of_a_spec_makes_another_text(self):
        """what is declared, not only the conditions: lists, kinds, who takes and gives words, ranks, what an undo does"""
        spec = EVERY
        self.assertEqual([f for f in fllc.whole(spec, '').findings if f[0] == 'error'], [])
        got = text_of(spec)
        for old, new in (('[ann, bob]', '[eve]'), ('open_from 08:00', 'open_from 09:00'), ('optional Room tree', 'optional Room'), ('size count', 'size text'), ('size count', 'size money'),
                         ('up optional Room, size', 'up optional Desk, size'), ('kind small | large', 'kind small | huge'), ('publishes Room(name)', 'publishes Room'), ('publishes Room(name)', 'publishes Desk'),
                         ('Kernel.Templates, Kernel.Person', 'Kernel.Templates'), ('[A0 business]', '[A0]'), ('[A0 business]', '[A0 technical]'), ('[E1 integrity]', '[E1 mandatory]'), ('X1 business', 'X1 functional'),
                         ('about Room, open_from', 'about Room'), ('behaviour:', 'build:'), ('X1 with care', 'X1'), ('within 10 minutes', 'within 10 hours'), ('within 10 minutes', 'within open_from minutes'), ('by drop(room = new Room)', 'by hide(room = new Room)'),
                         ('drop(room = new Room)', 'drop(room)'), ('r.state is note, Room.name', 'r.state is draft, Room.name'), ('note, Room.name', 'note'), ('undone when name = "x", by', 'undone by'), ('nick text trimmed', 'nick text trimmed cut at 9'),
                         ('nick text trimmed', 'nick text')):
            with self.subTest(old=old, new=new):
                self.assertIn(old, spec)
                self.assertNotEqual(text_of(spec.replace(old, new, 1)), got)
        for words in ('admins: ann, bob', 'size (a whole number)', 'kind (small or large)', 'Other specs may use: Room (its name)', 'none is ever inside itself', 'It is about: Room, open from',
                      'can be taken back with “drop”, within 10 minutes, where room is the new room', 'when the given name is "x"'):
            self.assertIn(words, got)

    def test_a_value_that_is_called_like_an_input(self):
        spec = START.replace('name text, seats count', 'name text, seats count, state draft | note').replace('with name, seats', 'with name, seats, state draft').replace('\ninvariants', """
  mark(known room, note text)
    requires room.state is note else not_yet                                 [M1]
    then room.name becomes note                                              [M2]

invariants""")
        got = text_of(spec)
        self.assertIn('the given room’s state is “note”. Otherwise', got)       # the value of the field, not what was sent
        self.assertIn('name becomes the given note', got)

    def test_a_or_an(self):
        spec = START.replace('Room', 'Office').replace('room', 'office')
        self.assertIn('already such an office', text_of(spec))

    def test_it_does_not_read_like_a_program(self):
        for path in SPECS:
            with self.subTest(os.path.relpath(path, ROOT)):
                with open(path, encoding='utf-8') as f:
                    spec = fllc.Spec(f.read(), path)
                e = english.Page(spec, path)
                for c in spec.commands:
                    for line in '\n'.join(e.command(c)).split('\n- '):
                        if line.startswith('### '):
                            continue
                        line = re.sub(r'\([\w-]+(?:, (?:fixed|mandatory|business|technical))*\)|“[^”]*”|"[^"]*"', '', line.strip())
                        self.assertNotRegex(line, r'[≤≥≠×÷<>=_]|\w\.\w|\b(actor|none|mod|requires|refuses)\b')

    def test_what_says_something_else_reads_otherwise(self):
        """every small change to a condition gives another sentence, on the examples and on this repository's own specs"""
        tried = 0
        for path in SPECS:
            with open(path, encoding='utf-8') as f:
                spec = fllc.Spec(f.read(), path)
            page = english.Page(spec, path)
            conds = [(page.top, i['text']) for i in spec.invariants]
            for r in spec.rules:
                if r['kind'] == 'reject' and not r.get('tmpl'):
                    rules = [x for x in spec.rules if x['cmd'] == r['cmd']]
                    conds.append((page.top.within(page.given(r['cmd'], rules)), r.get('need') or r['cond']))
            for e, text in conds:
                c = reader.cond(text)
                said = e.cond(c)
                for other in changed(c):
                    if meaning(other) != meaning(c):
                        tried += 1
                        self.assertNotEqual(e.cond(other), said, (path, text, other))
        self.assertGreater(tried, 1000)

    def test_a_value_that_is_called_none(self):
        spec = START.replace('people count fixed', 'people count fixed, proof none | seen, note optional text').replace('\ninvariants', '''
  look(known booking, note)
    requires booking.proof is none else seen_before                          [L1]
    requires booking.note is none else noted                                 [L2]
    then booking.proof becomes seen; booking.note becomes note               [L3]
  forget(known booking)
    then booking.proof becomes none; booking.note becomes none               [F1]

invariants''')
        got = text_of(spec)
        for words in ('the given booking’s proof is “none”. Otherwise', 'the given booking’s note is left open. Otherwise', 'proof becomes “seen”; the given booking’s note becomes the given note',
                      'proof becomes “none”; the given booking’s note becomes empty'):
            self.assertIn(words, got)

    def test_brackets_where_they_make_a_difference(self):
        spec = START.replace('people ≤ room.seats', '{}')
        said = lambda c: re.search(r'Only when:.*?too soon” \(B1\) - (.*?)\. Otherwise: “too small”', text_of(spec.format(c), ['book'])).group(1)
        self.assertEqual(said('people > 1 and (room.seats > 2 or people < 3)'),
                         'the given people is more than 1 and (either the given room’s seats is more than 2, or the given people is less than 3)')
        self.assertEqual(said('people > 1 and room.seats > 2 or people < 3'),
                         'either the given people is more than 1 and the given room’s seats is more than 2, or the given people is less than 3')
        self.assertEqual(said('(no Booking b: b.people > 1) and people > 2'), '(there is no booking for which that booking’s people is more than 1) and the given people is more than 2')
        self.assertEqual(said('not (people > 1 and people < 3)'), 'it is not so that (the given people is more than 1 and the given people is less than 3)')
        self.assertEqual(said('people × (room.seats + 1) > 4'), 'the given people times (the given room’s seats plus 1) is more than 4')

    def test_the_same_text_every_time_and_one_command_alone(self):
        self.assertEqual(text_of(START), text_of(START))
        one = text_of(START, ['book'])
        self.assertIn('### Book', one)
        self.assertNotIn('### Add room', one)
        self.assertNotIn('**Room**', one)

    def test_the_command(self):
        with tempfile.TemporaryDirectory() as d:
            run = lambda *a: subprocess.run([sys.executable, '-m', 'fll', 'read', *a], capture_output=True, text=True, cwd=d, env={**os.environ, 'PYTHONPATH': ROOT})
            for name, text in (('a.fll', START), ('b.fll', START.replace('people ≤', 'people =='))):
                with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            r = run('a.fll')
            self.assertEqual((r.returncode, r.stdout.split('\n')[0]), (0, '# Rooms'), r.stderr)
            r2 = run('a.fll', '-o', 'a.md')
            self.assertEqual((r2.returncode, r2.stdout), (0, 'a.md is there\n'))
            with open(os.path.join(d, 'a.md'), encoding='utf-8') as f:
                self.assertEqual(f.read(), r.stdout)
            r = run('a.fll', 'boook')
            self.assertEqual(r.returncode, 1)
            self.assertIn('Did you mean "book"?', r.stderr)
            r = run('b.fll')
            self.assertEqual(r.returncode, 1)
            self.assertIn('✗ b.fll: line 17', r.stderr)
            self.assertIn('fll check b.fll', r.stderr)
            self.assertEqual(run('c.fll').returncode, 2)


class OnTheSite(unittest.TestCase):
    """the page of the site that shows FLL next to its plain English (site/read_build.py)"""
    def test_nothing_is_left_out(self):
        import html
        site = os.path.join(HERE, '..', 'site')
        sys.path.insert(0, site)
        import read_build
        page = read_build.page()
        seen = ' '.join(html.unescape(re.sub(r'<[^>]*>', ' ', re.sub(r'</?b>', '', page))).split())
        for name in read_build.SPECS:
            path = os.path.join(HERE, '..', 'examples', name)
            with open(path, encoding='utf-8') as f:
                source = f.read()
            for text, said in ((source, 'source'), (english.read(path), 'plain')):
                parts = [' '.join(re.sub(r'^\s*(?:- |#+ )', '', p).replace('**', '').split()) for p in re.split(r'\n(?=\s*- |#)|\n\s*\n' if said == 'plain' else r'\n', text)]
                self.assertEqual([p for p in parts if p and p not in seen], [], (name, said))
        self.assertIn('Ships may stick out up to 10 metres', seen)
        self.assertEqual(re.findall(r'\{\w+\}|%[A-Z]+%', page), [])
        with open(os.path.join(site, 'home.html'), encoding='utf-8') as f:
            self.assertGreaterEqual(f.read().count('href="read/"'), 2)                       # in the menu and in the text


if __name__ == '__main__':
    unittest.main()
