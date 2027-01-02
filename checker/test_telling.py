#!/usr/bin/env python3
"""`fll new ONE.fli app.fll --from copy.fll` (telling.py, F48): the story between a spec and a changed copy of it. Applied on the spec, it gives the copy."""
import os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SPEC = '''context Loans
uses Kernel.Person, Kernel.Time
publishes Library card(holder)

glossary
  Library card: what somebody needs to borrow.
    holder Person fixed, kind child | grown | staff, seen count
    c is young means c.kind is child
  Loan: a book that somebody has.
    card Library card fixed, days count, back yes/no

settings
  most_days 21, most_loans 5

refusals
  closed, too_long, too_many, back_already

commands
  lend(new Loan id, known card, days)
    refuses days > most_days as too_long                      [R1 integrity]
    refuses card is young and days > 14 as too_many           [R2]
    then create Loan id with card, days, back = no            [R3]

  bring(known loan)
    refuses loan.back as back_already                         [B1]
    then loan.back becomes yes                                [B2]

  make_card(new Library card id, holder, kind)
    then create Library card id with holder, kind, seen = 0   [C1]

invariants
  I1 integrity every Loan l: l.days ≤ most_days

queries
  loans(card) gives the Loans of card

# Answers
#   Q1 How long may a book stay away? | three weeks | R1
'''


class Telling(unittest.TestCase):
    def no(self, text):
        """what is said of this copy; no story is written then"""
        self.write('odd.fll', text)
        code, said = self.fll('new', 'ODD.fli', 'app.fll', 'x', '--from', 'odd.fll')
        self.assertNotEqual(code, 0, said)
        self.assertFalse(os.path.exists(os.path.join(self.dir, 'ODD.fli')))
        return said

    def test_an_answer_that_was_there(self):
        """a story only adds answers. Another one under a number that is taken is not left out quietly"""
        longer = SPEC.replace('most_days 21', 'most_days 28')
        for copy in (longer.replace('| three weeks |', '| four weeks |'), longer.replace('| three weeks |', '| four weeks |') + '#   Q2 And then? | nothing | R1\n'):
            self.assertIn('Q1 is another answer in the copy', said := self.no(copy))
            self.assertIn(f'the next free number is Q{3 if "Q2" in copy else 2}', said)
        self.assertIn('Q1 is gone from the copy', self.no(longer.split('# Answers')[0]))
        self.assertIn('Q2 stands twice', self.no(longer + '#   Q2 One? | a | R1\n#   Q2 Two? | b | R1\n'))
        self.assertIn('type it in app.fll itself', self.no(SPEC + '#   Q2 One? | a | R1\n'))

    def test_a_name_that_is_taken(self):
        longer = SPEC.replace('most_days 21', 'most_days 28')
        self.assertIn('I1 stands twice', self.no(longer.replace('  I1 integrity', '  I1 business every Loan l: l.days ≥ 0\n  I1 integrity')))
        self.assertIn('B1 stands twice', self.no(longer.replace('[B2]', '[B1]')))
        self.assertIn('most_loans stands twice', self.no(longer.replace('most_loans 5', 'most_loans 5, most_loans 6')))
        self.assertIn('Loan stands twice', self.no(longer.replace('settings\n', '  Loan: again.\n    card Library card\n\nsettings\n')))

    def test_a_part_that_stands_twice(self):
        """`uses` and `invariants` on two places are read as one"""
        two = SPEC.replace('uses Kernel.Person, Kernel.Time', 'uses Kernel.Person\nuses Kernel.Time')
        self.write('app.fll', two)
        self.write('first.fll', two.replace('uses Kernel.Person', 'uses Kernel.Person, Kernel.Templates', 1))
        code, said = self.fll('new', 'USE-1.fli', 'app.fll', 'x', '--from', 'first.fll')
        self.assertEqual(code, 0, said)
        with open(os.path.join(self.dir, 'USE-1.fli'), encoding='utf-8') as f:
            self.assertIn('add use of Kernel.Templates', f.read())
        self.write('app.fll', two := SPEC.replace('queries\n', 'invariants\n  I2 integrity every Loan l: l.days ≤ 100\n\nqueries\n'))
        self.assertIn('`invariants` stands on two places', self.no(two.replace('≤ 100', '≤ 90')))

    def test_a_remark_with_room_before_it(self):
        self.write('next.fll', SPEC.replace('most_days 21', 'most_days 28').replace('settings\n', '#  very important\n# other\nsettings\n'))
        code, said = self.fll('new', 'NOTE-1.fli', 'app.fll', 'x', '--from', 'next.fll')
        self.assertEqual(code, 0, said)
        self.assertIn('#  very important', said)
        self.assertIn('# other', said)

    def test_a_published_word_gets_another_name(self):
        self.write('next.fll', SPEC.replace('Library card', 'Pass').replace('library_card', 'pass'))
        code, said = self.fll('new', 'NAME-1.fli', 'app.fll', 'x', '--from', 'next.fll')
        self.assertEqual(code, 0, said)

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name
        self.write('app.fll', SPEC)

    def write(self, name, text):
        with open(os.path.join(self.dir, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def fll(self, *args):
        r = subprocess.run([sys.executable, '-m', 'fll', *args], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertNotIn('Traceback', r.stderr)
        return r.returncode, r.stdout + r.stderr

    def told(self, *changes, spec=SPEC):
        """the lines of the story of these changes, [(what stands there, what comes there)]; applied, it gives the changed copy"""
        for a, b in changes:
            self.assertEqual(spec.count(a), 1, a)
            spec = spec.replace(a, b)
        self.write('app.next.fll', spec)
        if os.path.exists(os.path.join(self.dir, 'A-1.fli')):
            os.remove(os.path.join(self.dir, 'A-1.fli'))
        code, said = self.fll('new', 'A-1.fli', 'app.fll', 'A change', '--from', 'app.next.fll')
        self.assertEqual(code, 0, said)
        with open(os.path.join(self.dir, 'A-1.fli'), encoding='utf-8') as f:
            story = f.read()
        r = self.fll('increments', 'apply', 'app.fll', 'A-1.fli', '-o', 'out.fll', '--by', 'olga', '--owners', 'olga')
        self.assertEqual(r[0], 0, r[1])
        code, same = self.fll('read', 'out.fll')
        lines = lambda t: sorted(t.replace('out.fll', 'app.next.fll').split('\n'))
        self.assertEqual((code, lines(same)), (0, lines(self.fll('read', 'app.next.fll')[1])))
        return story.split('\n')[1:-1], said

    def test_one_word_in_a_long_line(self):
        lines, _ = self.told(('create Library card id with holder, kind, seen = 0', 'create Library card id with holder, kind, seen = 1'))
        self.assertEqual(lines, ['  set C1.then to "create Library card id with holder, kind, seen = 1", was "create Library card id with holder, kind, seen = 0"'])

    def test_each_part_in_its_smallest_form(self):
        lines, _ = self.told(('grown | staff, seen count', 'grown | staff | guest, seen count, note optional text'), ('means c.kind is child', 'means c.kind is child or guest'),
                             ('most_days 21', 'most_days 28'), ('closed, too_long, too_many', 'too_long, closed, too_many'), ('(known loan)', '(known loan, late yes/no)'),
                             ('the Loans of card', 'the Loans of card, by days'), ('integrity every', 'mandatory every'),
                             ('days > most_days as too_long                      [R1 integrity]', 'days > most_days as too_long                      [R1 mandatory]'))
        self.assertEqual(sorted(x.strip() for x in lines), sorted([
            'remove meaning from Library card: c is young means c.kind is child', 'add meaning to Library card: c is young means c.kind is child or guest',
            'add value to Library card.kind: guest', 'add field to Library card: note optional text', 'set setting.most_days to 28, was 21',
            *(lines[i].strip() for i, x in enumerate(lines) if 'refusals' in x), 'set bring.inputs to "known loan, late yes/no", was "known loan"',
            'set R1.rank to mandatory, was integrity', 'set I1.rank to mandatory, was integrity', 'set loans.gives to "the Loans of card, by days", was "the Loans of card"']))
        self.assertEqual(sum('refusals' in x for x in lines), 2)                 # one reason moves: out, and in again

    def test_what_comes_and_what_goes(self):
        lines, _ = self.told(('    refuses card is young and days > 14 as too_many           [R2]\n', ''), ('  closed, too_long, too_many, back_already', '  closed, too_long, back_already, lost_already'),
                             ('invariants\n', '  lose(known loan)\n    refuses loan.back as lost_already   [L1]\n    then loan.back becomes yes;\n      loan.days becomes 0               [L2]\n\ninvariants\n'),
                             (', most_loans 5', ''), ('    c is young means c.kind is child\n', ''), ('I1 integrity', 'I2 business every Loan l: l.days ≥ 0\n  I1 integrity'))
        for x in ('  retire R2', '  add command lose(known loan)', '    then loan.back becomes yes;', '      loan.days becomes 0               [L2]', '  remove setting most_loans 5', '  add invariant I2 business every Loan l: l.days ≥ 0'):
            self.assertIn(x, lines)

    def test_a_rule_that_says_it_another_way(self):
        lines, _ = self.told(('refuses loan.back as back_already ', 'requires not loan.back else back_already '))
        self.assertEqual([x.split('  [')[0].rstrip() for x in lines], ['  retire B1', '  add rule to bring: requires not loan.back else back_already'])

    def test_answers_go_along_and_remarks_are_named(self):
        lines, said = self.told(('most_days 21', 'most_days 28'), ('most_loans 5', 'most_loans 5   # the board said so'), ('| three weeks | R1', '| three weeks | R1\n#   Q2 And from now on? | four weeks | most_days'))
        self.assertEqual(lines, ['  set setting.most_days to 28, was 21', '', '  # Answers', '  #   Q2 And from now on? | four weeks | most_days'])
        self.assertIn('this one stays in app.next.fll:\n  # the board said so', said)

    def test_what_is_no_story(self):
        for change, why in ((('# Answers', '# Answers'), 'the two say the same'), (('context Loans', 'context Books'), 'another name'), (('days > most_days as', 'days >> most_days as'), 'app.next.fll is not well-formed FLL, at line 20')):
            with self.subTest(why):
                self.write('app.next.fll', SPEC.replace(*change))
                code, said = self.fll('new', 'A-2.fli', 'app.fll', '--from', 'app.next.fll')
                self.assertEqual((code, os.path.exists(os.path.join(self.dir, 'A-2.fli'))), (2, False))
                self.assertIn(why, said)
        for args in (('new', 'A-2.fli', 'app.fll', '--from'), ('new', '--from', 'app.next.fll'), ('new', 'A-2.fli', '--from', 'app.fll')):
            self.assertIn('--from names a copy of the spec', self.fll(*args)[1])


if __name__ == '__main__':
    unittest.main()
