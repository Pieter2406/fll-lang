#!/usr/bin/env python3
"""Examples are told in plain words and approved one by one (showing.py, approved.py; F35)."""
import json, os, re, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
from fll import cli

SPEC = cli.START.format(name='Rooms', file='app.fll')
CODE = r'#\d|\[\'|==|\b[a-z]+_[a-z]+ now|\w=\w|\bTrue\b|\bNone\b|\[\d'


class Examples(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name
        self.write('app.fll', SPEC)

    def write(self, name, text):
        with open(os.path.join(self.dir, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def read(self, name='app.examples.json'):
        with open(os.path.join(self.dir, name), encoding='utf-8') as f:
            return f.read()

    def fll(self, *args, ends=0):
        r = subprocess.run([sys.executable, '-m', 'fll', 'examples', *args], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertNotIn('fault in FLL', r.stderr)
        self.assertEqual(r.returncode, ends, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def status(self):
        return {e['id']: e['status'] for e in json.loads(self.read())}

    def test_from_made_to_approved(self):
        made = self.fll('gen', 'app.fll')
        for words in ('book-7           refused: “too small”, and nothing else is wrong', 'done, just at the limit of B2', 'fll examples show app.fll'):
            self.assertIn(words, made)
        told = self.fll('show', 'app.fll', 'book-7')
        self.assertRegex(told, r'book-7: refused: “too small”, and nothing else is wrong\n  Before:    room 1 \(seats \d\)\n  Asked:     book, by person 1: a new booking 1, room 1, slot day 1 at [\d:]+ to [\d:]+, people \d'
                               r'\n  Comes out: refused: “too small”\n')
        seats, people = re.search(r'seats (\d)', told)[1], re.search(r'people (\d)', told)[1]
        self.assertLess(int(seats), int(people))
        self.assertIn('fll examples approve app.fll book-7', told)
        for text in (made, self.fll('show', 'app.fll')):
            self.assertEqual([l for l in text.split('\n') if re.search(CODE, l)], [])
        self.fll('approve', 'app.fll', 'book-7', 'book-8')
        self.fll('reject', 'app.fll', 'book-5')
        got = self.status()
        self.assertEqual([got[n] for n in ('book-7', 'book-8', 'book-5', 'book-6')], ['approved', 'approved', 'rejected', 'proposed'])
        self.assertNotIn('book-7:', self.fll('show', 'app.fll'))                            # only what waits
        self.fll('approve', 'app.fll')
        self.assertEqual(set(self.status().values()), {'approved', 'rejected'})             # a no stays a no
        self.assertEqual(self.status()['book-5'], 'rejected')
        self.assertIn('No example waits', self.fll('show', 'app.fll'))

    def test_what_makes_a_difference(self):
        """`taken` is about another booking in this room, and a free slot is not"""
        self.fll('gen', 'app.fll')
        self.assertIn('booking', re.search('Before: .*', self.fll('show', 'app.fll', 'book-8'))[0])
        self.assertNotIn('booking', re.search('Before: .*', self.fll('show', 'app.fll', 'book-3'))[0])
        self.assertIn('there is no room 1', self.fll('show', 'app.fll', 'book-5'))
        self.assertIn('there is a new booking 1 (room 1, who person 1, slot day 1', self.fll('show', 'app.fll', 'book-3'))

    def test_an_approved_one_that_comes_out_otherwise(self):
        self.fll('gen', 'app.fll')
        self.fll('approve', 'app.fll')
        self.write('app.fll', SPEC.replace('people ≤ room.seats', 'people < room.seats').replace('who = actor', 'who = actor, seen = yes').replace('people count', 'people count, seen yes/no'))
        said = self.fll('check', 'app.fll', ends=1)
        self.assertIn('book-3: was approved as done, and is refused: “too small” now', said)
        self.assertIn('But now:   was approved as done, and is refused: “too small” now', self.fll('show', 'app.fll', 'book-3'))
        self.write('app.fll', SPEC.replace('with name, seats', 'with name, seats = seats + 1'))
        said = self.fll('check', 'app.fll', ends=1)
        self.assertRegex(said, r'add_room-1: what is there afterwards is not what it was: the seats of room 1 is \d, and was \d')

    def test_a_no_leads_somewhere(self):
        """as long as the spec still says what somebody rejected, that is something to mend; when it says otherwise, a new example comes in its place"""
        self.fll('gen', 'app.fll')
        self.assertIn('fll examples gen app.fll', self.fll('reject', 'app.fll', 'book-7'))
        self.fll('approve', 'app.fll')
        self.assertIn('book-7: somebody said that this is not what is wanted', self.fll('check', 'app.fll', ends=1))
        r = subprocess.run([sys.executable, '-m', 'fll', 'ci'], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertEqual((r.returncode, 'book-7' in r.stdout), (1, True), r.stdout)
        self.write('app.fll', SPEC.replace('people ≤ room.seats', 'people ≤ room.seats + 1'))
        self.assertIn('But now:   was rejected as refused', self.fll('show', 'app.fll', 'book-7'))
        self.assertRegex(self.fll('gen', 'app.fll'), r'refused: “too small”')
        self.assertNotIn('rejected', self.status().values())
        self.fll('check', 'app.fll')                                                        # the no has done its work, and every yes still holds
        self.assertIn('approved', self.status().values())

    PEOPLE = """context Mini
uses Kernel.Templates

glossary
  Employee is a Person: somebody who works here.
    hours count
  Shift: a turn at the desk.
    who Employee fixed, size count fixed

commands
  hire(new Employee id, hours)
    then create Employee id with hours   [A1]
  plan(new Shift id, known who Employee, size)
    requires size ≤ who.hours else too_much [B1]
    then create Shift id with who, size; emits shift.planned(id) [B2]
"""

    def test_people_and_what_is_sent(self):
        self.write('mini.fll', self.PEOPLE)
        self.fll('gen', 'mini.fll')
        told = self.fll('show', 'mini.fll')
        for words in ('refused: “duplicate employee”, and nothing else is wrong\n  Before:    person 1, an employee\n', 'refused: “unknown who”, and nothing else is wrong\n  Before:    person 1 is no employee\n',
                      'person 1 is an employee now (hours ', 'others are told “shift planned”'):
            self.assertIn(words, told)

    def test_what_cannot_be(self):
        self.assertIn('First: fll examples gen app.fll', self.fll('show', 'app.fll', ends=2))                                                 # none were made
        self.fll('gen', 'app.fll')
        was = self.read()
        for args, ends, words in ((('approve', 'app.fll', 'book-7', 'nope'), 2, 'no example nope'), (('reject', 'app.fll'), 2, 'fll examples'), (('approve', 'app.fll', '--all'), 2, 'fll examples')):
            self.assertIn(words, self.fll(*args, ends=ends))
            self.assertEqual(self.read(), was)

    def test_every_example_of_the_specs_here(self):
        """each can be told, and none of it is data"""
        for name in ('docking.fll', 'leave.fll', 'room-booking.fll'):
            with self.subTest(name):
                with open(os.path.join(ROOT, 'examples', name), encoding='utf-8') as f:
                    self.write(name, f.read())
                n = self.fll('gen', name).count('\n  ')
                told = self.fll('show', name)
                self.assertEqual(told.count('  Comes out: '), n)
                self.assertEqual([l for l in told.split('\n') if re.search(CODE + '|20000 days', l)], [])


if __name__ == '__main__':
    unittest.main()
