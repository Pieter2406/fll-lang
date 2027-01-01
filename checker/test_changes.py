#!/usr/bin/env python3
"""`fll read app.fll ONE.fli` tells in plain English what a story makes new, changes and takes away, and leaves none of it out
(F10 in self/fll.fll). Run: python3 test_changes.py"""
import glob, os, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import english, fllc, increments
from fll import cli
from test_english import EVERY

START = cli.START.format(name='Rooms', file='rooms.fll')
STORY = '''increment CAN-1 for story "Cancel a booking and close a room", based on {}
  # Answers
  #   Q1 Who may cancel?            | assumed: only who booked it | CAN12
  #   Q2 Can it be opened again?    | open                        |
  #   Q3 Is a closed room listed?   | yes, in grey                | close
  add field to Booking: status active | cancelled
  add field to Room: closed yes/no
  add setting max_people 20
  set B4.then to "create Booking id with room, slot, people, who = actor, status active", was "create Booking id with room, slot, people, who = actor"
  set A1.then to "create Room id with name, seats, closed = no", was "create Room id with name, seats"
  add rule to book: refuses room.closed as room_closed [CAN11]
  set B2.requires to "people ≤ room.seats and people ≤ max_people", was "people ≤ room.seats"
  add command cancel(known booking)
    requires booking.who = actor else not_yours [CAN12]
    then booking.status becomes cancelled [CAN13]
  add command close(known room)
    then room.closed becomes yes [CAN14]
'''


class Reads(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def file(self, name, text):
        with open(os.path.join(self.dir.name, name), 'w', encoding='utf-8') as f:
            f.write(text)
        return os.path.join(self.dir.name, name)

    def read(self, *files):
        r = subprocess.run([sys.executable, os.path.join(HERE, 'english.py'), *files], capture_output=True, text=True, cwd=self.dir.name)
        self.assertNotIn('Traceback', r.stderr)
        return r.returncode, r.stdout, r.stderr

    def story(self, text, spec=START):
        code, out, _ = self.read(self.file('rooms.fll', spec), self.file('S.fli', text.replace('based on {}', f'based on {increments.spec_hash(spec)}')))
        self.assertEqual(code, 0, out)
        return ' '.join(out.split())

    def test_what_is_new_otherwise_and_the_same(self):
        got = self.story(STORY)
        for words in ('# Cancel a booking and close a room Story CAN-1, on Rooms.',
                      '## New: what can be done ### Cancel Who: anybody Given: booking Only when: - the given booking’s who is the person who does this. Otherwise: “not yours” (CAN12)',
                      '- New: not when: the given room is marked “closed”. Then: “room closed” (CAN11)',
                      '- Was: only when: the given people is at most the given room’s seats. Otherwise: “too small” (B2) Now: only when: the given people is at most the given room’s seats and '
                      'the given people is at most the setting “max people”. Otherwise: “too small” (B2)',
                      '- **Booking** - New: status: active or cancelled', '- New: max people: 20',
                      '## Assumed, nobody was asked - Who may cancel? Only who booked it - Can it be opened again? Nobody answered this yet.',
                      'A line of the spec that is not named here stays as it was.'):
            self.assertIn(words, got)
        for same in ('(B1)', '(B3', 'I1', 'name: a text', 'in grey', '### Close Who: anybody Given: room Only when'):
            self.assertNotIn(same, got)

    def test_what_is_gone_and_what_stands_around_it(self):
        spec = START.replace('\ncommands\n', '\nsettings\n  admins [ann]\n\ncommands\n').replace('\ninvariants', '\n  lock(known room)\n    then room.seats becomes 0                    [L1]\n\ninvariants')
        got = self.story('''increment X-1 for story "Less", based on {}
  depends on A-1, A-2
  toggle small-one
  retire B1
  retire L1
  retire I2
  set setting.admins to [ann, bob], was [ann]
''', spec)
        for words in ('It comes after A-1, A-2. It can be switched on and off, by “small-one”.', '- Gone: only when: the end of the given slot is after', '- Gone: then: the given room’s seats becomes 0 (L1)',
                      '- Gone: For every booking: that booking’s people is at most', '- Was: admins: ann Now: admins: ann, bob'):
            self.assertIn(words, got)
        self.assertNotIn('Assumed', got)
        got = self.story('increment X-2 for story "Heavier", based on {}\n  set B2.rank to integrity, was functional\n')
        self.assertIn('“fixed” is changed only by an owner of the spec', got)        # a word behind a line is told

    def test_nothing_is_left_out(self):
        """whatever differs between two versions is told: every line of the whole reading that only one of them has"""
        flat = lambda path: {' '.join(re.sub(r'^\s*- ', '', l).split()) for l in re.split(r'\n(?=\s*- |\n|#|[A-Z])', english.read(path)) if l.strip() and not l.startswith(('#', 'Behind a line', '\nBehind a line'))}
        tried = 0
        first = self.file('a.fll', EVERY)
        for old, new in (('[ann, bob]', '[eve]'), ('08:00', '09:00'), ('optional Room tree', 'optional Room'), ('size count', 'size text'), ('publishes Room(name)', 'publishes Room'),
                         ('[A0 business]', '[A0]'), ('about Room, open_from', 'about Room'), ('X1 with care', 'X1'), ('within 10 minutes', 'within 10 hours'), ('state is note else', 'state is draft else'),
                         ('  hide(known room)\n', '  hide(known room) by Person\n'), ('Desk: a desk.', 'Desk: a table.'), ('best(room)', 'worst(room)'), ('Q1 integrity', 'Q2 integrity')):
            self.assertIn(old, EVERY)
            second = self.file('b.fll', EVERY.replace(old, new, 1))
            code, out, _ = self.read('--from', first, second)
            got, a, b = ' '.join(out.split()), flat(first), flat(second)
            self.assertTrue(a != b, (old, new))
            for line in a ^ b:
                tried += 1
                body = re.sub(r'\s*\(\w+(, \w+)*\)$', '', line)
                self.assertIn(body, got, (old, new))
        self.assertGreater(tried, 20)

    def test_every_story_of_this_repository(self):
        """each change of a story on an example names what it changes"""
        spec = os.path.join(ROOT, 'examples', 'room-booking.fll')
        for path in sorted(glob.glob(os.path.join(ROOT, 'examples', 'increments', '*.fli'))):
            with open(path, encoding='utf-8') as f:
                inc = increments.Increment(f.read())
            with self.subTest(os.path.basename(path)):
                code, out, err = self.read(spec, path)
                if code:                                        # it stands on another story
                    self.assertTrue(inc.depends, out)
                    continue
                for op in inc.changes:
                    name = op.field if op.target == 'settings' else op.target.split('.')[-1].split('(')[0]
                    self.assertIn(english.low(name), out + english.low(out), op)

    def test_no_change_and_mistakes(self):
        a = self.file('a.fll', START)
        self.assertIn('It changes nothing of what the spec says', self.read('--from', a, a)[1])
        code, _, out = self.read(a, self.file('S.fli', 'increment S-1 for story "x", based on 000000000000\n  retire B77\n'))
        self.assertEqual((code, '\n✗ ' in out), (1, True))
        self.assertIn('B77', out)
        got = self.story(STORY.replace('Q2 Can it be opened again?', 'and so on'))
        self.assertIn('This part of the story cannot be read', got)
        code, _, out = self.read(a, 'nowhere.fli')
        self.assertEqual((code, out), (2, '✗ nowhere.fli: No such file or directory\n'))


class NotRight(unittest.TestCase):
    """a story or a spec that is wrong is read all the same, and the reader is told so first"""
    RIGHT = 'context Desk\n\nglossary\n  Tool: a thing.\n    name text, value count\n\ncommands\n  price(known tool, value)\n    then tool.value becomes value  [P1]\n'
    WRONG = RIGHT.replace('then tool.value', 'then tool.worth')
    STORY = 'increment A-1 for story "More", based on {}\n  add rule to price: refuses {} as no_price [P2]\n'

    def told(self, spec, cond=None, tool='english'):
        import increments
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('app.fll', spec), ('A-1.fli', self.STORY.format(increments.spec_hash(spec), cond))):
                with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            r = subprocess.run([sys.executable, os.path.join(HERE, tool + '.py'), 'app.fll', *(['A-1.fli'] if cond else [])], capture_output=True, text=True, cwd=d)
        self.assertNotIn('Traceback', r.stderr)
        return ' '.join((r.stdout + r.stderr).split())

    def test_all_is_right(self):
        for said in (self.told(self.RIGHT), self.told(self.RIGHT, 'value = 0')):
            self.assertNotIn('Not right yet', said)

    def test_the_story_is_wrong(self):
        said = self.told(self.RIGHT, 'value = nothing_at_all')
        self.assertIn('**Not right yet.** With this story the spec has 1 error: P2: unknown word "nothing_at_all"', said)
        self.assertLess(said.index('Not right yet'), said.index('## Changed'))

    def test_the_spec_was_wrong_before(self):
        said = self.told(self.WRONG, 'value = 0')
        self.assertRegex(said, r'\*\*Not right yet\.\*\* Without this story the spec has \d errors? already: .*Put that right first\. To see it in plain words: fll check app\.fll\.')
        for tool in ('unsaid', 'gaps', 'story'):
            self.assertIn('fll check app.fll', self.told(self.WRONG, 'value = 0', tool), tool)
        self.assertNotIn('With this story the spec has', self.told(self.WRONG, 'value = 0', 'gaps'))

    def test_a_spec_alone(self):
        self.assertRegex(self.told(self.WRONG), r'^# Desk \*\*Not right yet\.\*\* The checker finds \d mistakes? .*`fll check app\.fll` tells what to do\. ## Words')


if __name__ == '__main__':
    unittest.main()
