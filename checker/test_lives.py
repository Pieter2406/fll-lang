#!/usr/bin/env python3
"""The steps that lead to a broken guarantee, from an app with nothing in it (lives.py; F19 in self/fll.fll). Run: python3 test_lives.py"""
import glob, os, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fllc, lives

DESK = '''context Desk
uses Kernel.Templates

glossary
  Tool: a thing.
    name text, state in | out
  Loan: a Tool that somebody has.
    tool Tool fixed, who Person fixed, status open | closed, renewals count, due date

settings
  most 2

commands
  add_tool(new Tool id, name text)
    then create Tool id with name, state in  [T1]

  lend(new Loan id, known tool, due)
    requires tool.state is in else not_in  [L1 integrity]
    then create Loan id with tool, who = actor, status open, renewals = 0, due  [L2]
    then tool.state becomes out  [L3]

  bring_back(known loan)
    requires loan.status is open else closed  [B1 integrity]
    then loan.status becomes closed; loan.tool.state becomes in  [B2]

  renew(known loan)
    requires loan.status is open else closed  [R1]
    requires loan.renewals < most else too_often  [R2]
    then loan.renewals becomes loan.renewals + 1  [R3]

invariants
  I1 integrity no two open Loan a, b: a.tool = b.tool
  I2 functional every Loan l: l.renewals ≤ most
  I3 integrity every open Loan l: l.tool.state is out
'''
WITHOUT = {'L1': ('I1', 'lend'), 'R2': ('I2', 'renew')}          # the rule that is taken out: what can then be broken, and by what


def without(text, id):
    return re.sub(rf'(?m)^.*\[{id}[ \]].*\n', '', text)


class Steps(unittest.TestCase):
    def check(self, text, tool='plainly.py'):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'app.fll'), 'w', encoding='utf-8') as f:
                f.write(text)
            r = subprocess.run([sys.executable, os.path.join(HERE, tool), 'app.fll'], capture_output=True, text=True, cwd=d)
        self.assertNotIn('Traceback', r.stderr)
        return r.stdout

    def test_the_spec_is_right(self):
        self.assertIn('no mistakes found', self.check(DESK))

    def test_what_is_proved_never_goes_wrong(self):
        """no life may break what the solver proved: then one of the two would be wrong"""
        for path in (None, *(os.path.join(ROOT, 'examples', n) for n in ('docking.fll', 'room-booking.fll', 'leave.fll'))):
            text = DESK if path is None else fllc.read_spec(path)
            those = lives.Lives(text, path)
            those_lives = lives.LIVES
            lives.LIVES = 150
            those.left = 10 ** 6
            try:
                for id in those.text:
                    for cmd in those.spec.commands:
                        self.assertIsNone(those.steps(id, cmd), (path, id, cmd))
            finally:
                lives.LIVES = those_lives

    def test_a_rule_that_is_missing(self):
        for rule, (id, cmd) in WITHOUT.items():
            with self.subTest(rule):
                out = self.check(without(DESK, rule))
                self.assertIn(f'{id} can be broken by {cmd}', out)
                told = re.search(r'It can really come about\. From the first day on:\n((?:     .*\n)+)', out)
                self.assertTrue(told, out)
                self.assertTrue(told[1].splitlines()[0].startswith('     1. Add tool'))          # nothing is there, so this comes first
                self.assertIn(cmd, told[1].splitlines()[-1].lower())
                self.assertNotIn('never come about', out)

    def test_the_mistake_on_the_front_page(self):
        """a ship must be there, two docks, a stay and a move: most of what is tried at random is refused, and that may not use up a life"""
        path = os.path.join(ROOT, 'examples', 'docking.fll')
        spec = fllc.read_spec(path)
        for text, id, last in ((without(spec, 'V1'), 'I2', 6), (re.sub(r'(?s)    requires no docked Stay s: s ≠ stay.*?\[V2 integrity\]\n', '', spec), 'I1', 9)):
            with self.subTest(id):
                self.assertNotEqual(text, spec)
                steps = lives.Lives(text, path).steps(id, 'move')
                self.assertTrue(steps)
                self.assertLessEqual(len(steps), last)
                self.assertIn('move', steps[-1][1].lower())
                self.assertNotIn('No rule says', str(steps))                                  # `with dock, ship, slot` says it, also for a period
                self.assertNotIn('days ago', str(steps))

    def test_only_the_steps_that_matter(self):
        two = lives.Lives(without(DESK, 'L1')).steps('I1', 'lend')
        self.assertEqual([re.sub(r'^\d+ days? later: ', '', s.lower()).split(':')[0].split(',')[0] for n, s in two], ['add tool', 'lend', 'lend'])
        many = lives.Lives(without(DESK, 'R2')).steps('I2', 'renew')
        self.assertEqual(sum('renew' in s.lower() for n, s in many), 3)                        # `most` is 2: the third is one too many
        self.assertEqual(len(many), 5)

    def test_the_same_every_time(self):
        self.assertEqual(*(lives.Lives(without(DESK, 'L1')).steps('I1', 'lend') for _ in range(2)))

    def test_the_words(self):
        (_, first), *_ = lives.Lives(without(DESK, 'L1')).steps('I1', 'lend')
        self.assertRegex(first, r'^Add tool: a new tool 1, name “[^”]*”$')

    def test_a_case_that_only_the_proof_can_reach(self):
        """without I3 the same guarantee fails its proof, and no life leads there: then no steps may be told"""
        out = self.check(without(DESK, 'L1').replace('  lend(new Loan id, known tool, due)\n', '  lend(new Loan id, known tool, due)\n    requires tool.state is in else not_in  [L1 integrity]\n')
                         .replace('  I3 integrity every open Loan l: l.tool.state is out\n', ''))
        self.assertIn('I1 can be broken by lend', out)
        self.assertNotIn('It can really come about', out)

    def test_not_while_a_rule_cannot_be_read(self):
        self.assertNotIn('It can really come about', self.check(without(DESK, 'L1').replace('tool.state becomes out', 'tool.state becomes gone')))

    def test_what_was_there_already_is_told(self):
        """no action makes a tool here: then the steps begin with one, and say how it is"""
        steps = lives.Lives(without(DESK, 'L1').replace('  add_tool(new Tool id, name text)\n    then create Tool id with name, state in  [T1]\n\n', '')).steps('I1', 'lend')
        self.assertRegex(steps[0][1], r'^There already: tool 1 \(state (in|out)\)$')
        self.assertEqual([n for n, _ in steps], [None, 1, 2])

    def test_what_no_rule_fills_in_is_told(self):
        text = DESK.replace('due date\n', 'due date, lost yes/no\n') + '  I4 functional every Loan l: not l.lost\n'
        steps = lives.Lives(text).steps('I4', 'lend')
        self.assertEqual(steps[-1], (None, '(No rule says what “lost” of the new loan is. Here: yes.)'))
        self.assertNotIn('“due”', ' '.join(s for _, s in steps))                            # (due comes with the action)

    def test_who_is_on_a_list_is_told(self):
        text = DESK.replace('glossary\n', 'glossary\n  Clerk is a Person: who works here.\n    p is a Clerk means p in clerks\n') + '  I4 functional every Loan l: l.who is a Clerk\n'
        self.assertEqual(lives.Lives(text).steps('I4', 'lend')[-1], (None, '(On the list “clerks”: none of them.)'))

    def test_a_period_that_ends_before_it_starts(self):
        text = DESK.replace('due date\n', 'due date, slot period\n').replace('tool, due)', 'tool, due, slot)').replace('renewals = 0, due', 'renewals = 0, due, slot')
        self.assertTrue(lives.Lives(text + '  I4 functional every Loan l: l.slot.end > l.slot.start\n').steps('I4', 'lend'))

    def test_a_guarantee_of_every_spec_is_not_said_to_be_tried(self):
        out = self.check(DESK.replace('    then loan.renewals becomes loan.renewals + 1', '    then loan.renewals becomes loan.renewals - 1'))
        self.assertIn('is never below 0', out)
        self.assertNotIn('No steps', out)

    def test_a_function_that_the_spec_leaves_open(self):
        text = without(DESK, 'R2').replace('due date\n', 'due date\n    late(l Loan) gives yes/no\n').replace('    then loan.renewals becomes', '    refuses late(loan) as late  [R4]\n    then loan.renewals becomes')
        self.assertIn((None, '(Here “late” is always no.)'), lives.Lives(text).steps('I2', 'renew'))


if __name__ == '__main__':
    unittest.main()
