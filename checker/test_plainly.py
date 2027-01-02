#!/usr/bin/env python3
"""`fll check` tells the outcome first, then every mistake with its line, a case and what to do (F7 in self/fll.fll).
Run: python3 test_plainly.py"""
import os, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
from fll import cli
import plainly

ROOT = os.path.dirname(HERE)

GOOD = cli.START.format(name='Rooms', file='rooms.fll')
BROKEN = GOOD.replace('people count fixed', 'people count').replace('\ninvariants\n', '''
  change_people(known booking, people)
    then booking.people becomes people                                       [C1]

invariants
''')


class Plainly(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def check(self, text, *more, tool='plainly.py', name='rooms.fll'):
        with open(os.path.join(self.dir.name, name), 'w', encoding='utf-8') as f:
            f.write(text)
        r = subprocess.run([sys.executable, os.path.join(HERE, tool), *more, name], capture_output=True, text=True, cwd=self.dir.name)
        self.assertEqual(r.stderr, '')
        return r.returncode, r.stdout

    def line(self, text, part):
        return next(i for i, l in enumerate(text.split('\n'), 1) if part in l)

    def test_no_mistakes(self):
        code, out = self.check(GOOD)
        self.assertEqual(code, 0)
        self.assertEqual(out.split('\n')[0], '✓ rooms.fll: no mistakes found')
        self.assertIn('I1, I2 always hold, whatever people do', out)
        self.assertIn('add_room, book can be done, and every reason to refuse can happen', out)
        self.assertNotIn('[P3]', out)
        self.assertLess(len(out.split('\n')), 20)
        self.assertIn('fll check --all rooms.fll', out)

    def test_a_mistake_with_its_lines_a_case_and_what_to_do(self):
        code, out = self.check(BROKEN)
        self.assertEqual(code, 1)
        lines = out.split('\n')
        self.assertEqual(lines[0], '✗ rooms.fll: one thing to mend')
        self.assertEqual(lines[2], 'I2 can be broken by change_people  (P3)')
        self.assertIn(f'line {self.line(BROKEN, "I2 functional")}: I2 functional every Booking b: b.people ≤ b.room.seats', out)
        self.assertIn(f'line {self.line(BROKEN, "change_people")}: change_people(known booking, people)', out)
        self.assertRegex(out, r'For example\n +before: +Booking 1 .*\n(?: {15}.*\n)* +asked: +booking Booking 1, people \d+.*\n +then: +Booking 1.people becomes \d+\n +so: +it no longer holds for Booking 1\n')
        self.assertIn('What to do: let change_people refuse this case (`requires … else …`), or change I2 when it asks too much', out)
        self.assertNotIn('I2 always', out)                          # what is broken is not among what always holds
        self.assertIn('I1 always holds', out)

    def test_a_field_that_a_new_thing_does_not_get(self):
        """then nothing has to be refused: the field has to be filled in"""
        text = GOOD.replace('people count fixed\n', 'people count fixed, guest optional Person\n').replace('I1 ', 'I9 functional every Booking b: b.guest is none\n  I1 ')
        code, out = self.check(text)
        self.assertEqual(code, 1)
        said = ' '.join(out.split())
        self.assertIn('What to do: say what “guest” of the new Booking is, where book makes it: `create Booking … with …, guest = none`.', said)
        self.assertNotIn('let book refuse this case', said)

    def test_a_field_of_that_name_of_something_else(self):
        """the guarantee speaks of the total of the order, not of that of its line"""
        code, out = self.check('context Shop\nglossary\n  Order: what somebody buys.\n    total money\n  Line: one thing of an Order.\n    order Order fixed, total money\ncommands\n'
                               '  order_it(new Order id)\n    then create Order id with total = 0  [O1]\n  add_line(new Line id, known order, price money)\n    requires price > 0 else no_price  [L0]\n'
                               '    then create Line id with order  [L1]\n    then order.total becomes order.total + price  [L2]\ninvariants\n  I1 functional every Order o: o.total ≤ 1000\n')
        said = ' '.join(out.split())
        self.assertEqual(code, 1)
        self.assertNotIn('of the new Line', said)
        self.assertIn('let add_line refuse this case', said)

    def test_a_kind_of_person_behind_is(self):
        text = 'context Pay\nuses Kernel.Person\nglossary\n  Finance is a Person: who pays.\n    since date\n  Bill: a bill.\n    paid yes/no\ncommands\n  pay(known bill)\n    requires actor is %s else not_allowed  [P1]\n    then bill.paid becomes yes  [P2]\n'
        self.assertIn('Write `is a Finance`', ' '.join(self.check(text % 'Finance')[1].split()))
        self.assertEqual(self.check(text % 'a Finance')[0], 0, self.check(text % 'a Finance')[1])

    def test_what_is_broken_is_not_called_proved(self):
        code, out = self.check(BROKEN.replace('people count\n', 'people count fixed\n'))
        self.assertIn('Booking.people is fixed, but change_people can change it', out)
        self.assertRegex(out, r'- Booking.room, Booking.slot, Booking.who never change')
        code, out = self.check(GOOD.replace('requires people ≤ room.seats', 'requires people ≤ people + 1'))
        self.assertIn('can never apply', out)
        self.assertNotIn('every reason to refuse', out)

    def test_what_follows_from_a_mistake_comes_behind_it(self):
        code, out = self.check(BROKEN.replace('people ≤ room.seats', 'people ≤ room.seat'))
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith('✗ rooms.fll: 2 things to mend\n\n1. B2: "Room" has no field "seat". Did you mean "seats"?  (T3)\n'), out)
        first, _, later = out.partition('Look at these again after that')
        self.assertIn('I2 can be broken by change_people', first)
        self.assertNotIn('I2 can be broken by book', first)
        self.assertIn('I2 can be broken by book', later)            # but it is told

    def test_what_was_not_read_is_not_called_proved(self):
        """a rule that could not be read may be the one that breaks it: here the seats become 0, there nobody can ever shut it"""
        spec = GOOD.replace('\ninvariants\n', """
  empty(known room, seats)
    then room.seats becomes sets                                             [C1]

invariants
  I9 functional every Room r: r.seats ≥ 0
""")
        code, out = self.check(spec)
        self.assertEqual(code, 1)
        self.assertNotIn('always hold', out)
        self.assertNotIn('never change', out)
        self.assertIn('add_room, book can be done', out)
        self.assertRegex(out, r'Not known until empty can be read: whether the statements stay true')
        self.assertIn(f'line {self.line(spec, "[C1]")}: then room.seats becomes sets [C1]', out)      # the line itself, not only its command
        code, out = self.check(GOOD.replace('requires people ≤ room.seats', 'requires people ≤ room.seat'))
        self.assertNotRegex(out, r'book can be done|every reason|always hold')
        self.assertIn('add_room can be done', out)

    def test_what_refuses_everything_is_named(self):
        spec = GOOD.replace('requires people ≤ room.seats else too_small', 'requires people > 5 else too_few                             [B8]\n    requires people < 3 else too_many')
        code, out = self.check(spec)
        self.assertIn('book: can never be accepted (B8 and B2 together refuse everything)', out)
        self.assertIn(f'line {self.line(spec, "[B8]")}: requires people > 5', out)
        self.assertIn('mend one of the rules named here', out)

    def test_a_line_that_is_no_fll(self):
        code, out = self.check(GOOD.replace('people ≤ room.seats', 'people == room.seats').replace('[B4]', ''))
        self.assertEqual(code, 1)
        n = self.line(GOOD, 'people ≤ room.seats')
        self.assertTrue(out.startswith('✗ rooms.fll: 2 lines are not written as FLL, so nothing was proved yet\n'), out)
        self.assertIn(f'\n1. line {n}: two things are the same: write `=` or `is`\n     requires people == room.seats else too_small', out)
        shown = out.split('\n')
        caret = next(i for i, l in enumerate(shown) if l.strip() == '^')
        self.assertEqual(shown[caret - 1][shown[caret].index('^') - 1:][:2], '==')      # it points at the place
        self.assertIn('a rule has an id at its end', out)
        self.assertNotIn('expected', out)                           # what to write says more than what could stand there

    def test_a_line_without_advice_says_what_could_stand_there(self):
        code, out = self.check(GOOD.replace('people ≤ room.seats', 'people ≤ ≤'))
        self.assertIn('"≤" cannot stand here: expected a value', out)
        self.assertIn('one line is not written as FLL', out)

    def test_everything_as_before_with_all(self):
        for text in (GOOD, BROKEN, GOOD.replace('requires people', 'require people')):
            self.assertEqual(self.check(text, '--all'), self.check(text, tool='fllc.py'))

    def test_what_every_spec_is_held_to_has_a_name_in_words(self):
        code, out = self.check('''context T
glossary
  Box: a box.
    size count, slot period, up optional Box tree
commands
  less(known box, slot, up)
    then box.size becomes box.size - 1; box.slot becomes slot; box.up becomes up [A2]
''')
        for what in ('Box.size is never below 0', 'Box.slot never ends before it starts', 'no Box is inside itself', 'Box.up always points at a Box that is there'):
            self.assertIn(f'"{what}" can be broken by less', out)
        self.assertNotRegex(out, r'[NTI]0\.|\[\d+, \d+\)')
        self.assertIn('What to do: let less refuse this case (`requires … else …`)\n', out)
        self.assertNotIn('or change', out)                          # nobody wrote it, so nobody can change it

    def test_what_nothing_proves_is_said(self):
        code, out = self.check(GOOD + '\npromises\n  P1 business eventually every Booking ends\n\naxioms\n  X1 business Quick: a room is found in three clicks.\n')
        self.assertEqual(code, 0)
        self.assertRegex(out, r'Not proved:\n(.*\n)*.*X1: for a person or an AI to judge')
        self.assertIn('P1: about later moments', out)
        many = ''.join(f'  X{n} business Quick: a room is found in {n} clicks.\n' for n in range(1, 31))
        self.assertIn('X9, X10 and 20 more: for a person', self.check(GOOD + '\naxioms\n' + many)[1])

    def test_a_warning_is_told_and_is_no_mistake(self):
        code, out = self.check(GOOD.replace('seats count', 'seats count, state open | shut').replace('with name, seats', 'with name, seats, state open'))
        self.assertEqual(code, 0)
        self.assertRegex(out, r'Worth a look, not wrong:\n  - Room.state is never set to shut')

    def test_more_files_and_files_that_are_not_there(self):
        self.check(BROKEN, name='b.fll')
        with open(os.path.join(self.dir.name, 'a.fll'), 'w', encoding='utf-8') as f:
            f.write(GOOD)
        run = lambda *a: subprocess.run([sys.executable, os.path.join(HERE, 'plainly.py'), *a], capture_output=True, text=True, cwd=self.dir.name)
        r = run('a.fll', 'b.fll')
        self.assertEqual(r.returncode, 1)
        self.assertIn('✓ a.fll', r.stdout)
        self.assertIn('✗ b.fll', r.stdout)
        r = run('c.fll')
        self.assertEqual((r.returncode, r.stdout.startswith('✗ c.fll: No such file')), (2, True), r.stdout)
        self.assertEqual(run('--al', 'a.fll').returncode, 2)

    def test_not_proved_is_said_first(self):
        """a guarantee that the checker could not decide is no advice, and there is no tick above it (F24)"""
        run = lambda *a: subprocess.run([sys.executable, os.path.join(HERE, 'plainly.py'), *a], capture_output=True, text=True, cwd=self.dir.name)
        leave = os.path.join(ROOT, 'examples', 'leave.fll')
        r = run(leave)
        first, rest = r.stdout.split('\n', 1)
        self.assertEqual((r.returncode, first), (0, f'? {leave}: no mistakes found, but 3 things are not proved and 3 things are for a person to decide'), r.stdout)
        self.assertNotIn('✓', r.stdout)
        part = rest.split('Not proved here, so a test of your app has to watch it:\n')[1].split('\n\n')[0]
        self.assertEqual(part.count('  - '), 3, part)
        self.assertIn('I4', part)
        self.assertNotIn('I4', rest.partition('Worth a look, not wrong:')[2].split('\n\n')[0])
        self.assertEqual(run('--strict', leave).returncode, 1)
        with open(os.path.join(self.dir.name, 'good.fll'), 'w') as f:
            f.write(GOOD)
        r = run('--strict', 'good.fll')
        self.assertEqual((r.returncode, r.stdout[:1]), (0, '✓'), r.stdout)
        self.assertNotIn('Not proved here', r.stdout)

    def test_no_answer_in_time_is_not_proved(self):
        """whatever the solver gave up on counts, not only a guarantee"""
        text, spec = plainly.fllc.prove(os.path.join(ROOT, 'examples', 'docking.fll'))
        for code, msg in (('P1', 'land: the solver could not decide whether its effects contradict'), ('P2', 'R1: the solver could not decide whether it can apply'),
                          ('P3', 'I2 with move: the solver could not decide (timeout)'), ('P6', 'Stay.ship with move: the solver could not decide')):
            spec.findings.append(('warn', code, msg))
        lines = list(plainly.Report('docking.fll', text, spec).lines())
        self.assertEqual(lines[0], '? docking.fll: no mistakes found, but 4 things are not proved')
        spec.findings = [f for f in spec.findings if f[0] != 'warn'] + [('warn', 'P3', 'I2 with move: the solver could not decide (timeout)'), ('error', 'P2', 'R1: can never apply')]
        lines = list(plainly.Report('docking.fll', text, spec).lines())
        self.assertEqual(lines[0], '✗ docking.fll: one thing to mend, and one thing is not proved')

    def test_the_fll_command_uses_it(self):
        self.check(GOOD)
        r = subprocess.run([sys.executable, '-m', 'fll', 'check', 'rooms.fll'], capture_output=True, text=True, cwd=self.dir.name,
                           env={**os.environ, 'PYTHONPATH': os.path.join(HERE, '..')})
        self.assertEqual((r.returncode, r.stdout.split('\n')[0]), (0, '✓ rooms.fll: no mistakes found'))


if __name__ == '__main__':
    unittest.main()
