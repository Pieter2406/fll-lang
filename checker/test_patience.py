#!/usr/bin/env python3
"""Work that takes long says how far it is, and stops when it was told to; what was not looked at then is named, never called fine.
And a field that becomes another kind of field (a text that becomes a choice) stops no tool."""
import contextlib, io, os, subprocess, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, gaps, story
from core import patience

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(HERE, '..', 'examples')
SHOP = '''context Shop
glossary
  Size: how big.
    nr count
  Shirt: a thing to wear.
    colour %s, price count
commands
  add(new Shirt id, %scolour, price count)
    refuses price = 0 as free  [R1]
    then create Shirt id with colour, price  [F1]
  paint(known shirt, %scolour)
    refuses shirt.price = 0 as free  [R2]
    then shirt.colour becomes colour  [F2]
'''
KINDS = ['text', 'red | blue', 'yes/no', 'count', 'Size']


def shop(kind):
    known = 'known ' * (kind == 'Size')
    return SHOP % (kind, known, known)


def slow(n):
    time.sleep(.15)
    return n * 2


class Telling(unittest.TestCase):
    def setUp(self):
        kept = patience.FIRST, patience.EVERY, patience.END[0], patience.LAST[0]
        self.addCleanup(lambda: (setattr(patience, 'FIRST', kept[0]), setattr(patience, 'EVERY', kept[1]),
                                 patience.END.__setitem__(0, kept[2]), patience.LAST.__setitem__(0, kept[3])))

    def test_quiet_when_it_is_quick(self):
        patience.FIRST = 10 ** 6
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(patience.spread('work', slow, range(3)), [0, 2, 4])
        self.assertEqual(said.getvalue(), '')

    def test_how_far(self):
        patience.FIRST, patience.EVERY = 0, .04
        for how in (None, 'nowhere'):                          # in processes, and where there are none
            with contextlib.redirect_stderr(io.StringIO()) as said:
                self.assertEqual(patience.spread('work', slow, range(5), how=how), [0, 2, 4, 6, 8])
            self.assertRegex(said.getvalue(), r'min: work, \d of 5\n')

    def test_also_during_one_large_piece(self):
        patience.FIRST, patience.EVERY = 0, .04
        with contextlib.redirect_stderr(io.StringIO()) as said:
            patience.spread('work', slow, range(2))
        self.assertIn('work, 0 of 2', said.getvalue())

    def test_the_end(self):
        self.assertFalse(patience.over())
        self.assertEqual(patience.taken(['a', '--minutes', '0.0001', 'b']), ['a', 'b'])
        time.sleep(.02)
        self.assertTrue(patience.over())
        for wrong in (['--minutes'], ['--minutes', '0'], ['--minutes', 'soon'], ['--minutes', 'nan'], ['--minutes', 'inf']):
            with self.assertRaises(ValueError):
                patience.taken(wrong)


class TimeIsUp(unittest.TestCase):
    def run_tool(self, tool, *more):
        r = subprocess.run([sys.executable, os.path.join(HERE, tool), os.path.join(EXAMPLES, 'docking.fll'), os.path.join(EXAMPLES, 'docking.DOCK-7.fli'), *more],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_story(self):
        """every command still has tests, and what was not tried is named"""
        with tempfile.TemporaryDirectory() as d:
            said = self.run_tool('story.py', '--minutes', '0.0001', '-o', d)
            self.assertTrue(os.path.getsize(os.path.join(d, 'tests.json')) > 100)
        self.assertIn('not tried: the time was up', said)
        self.assertIn('not every mistake was tried', said)
        self.assertNotIn('the time was up', self.run_tool('story.py', '--minutes', '30'))

    def test_gaps(self):
        self.assertIn('a case that is not shown here may still be there', self.run_tool('gaps.py', '--minutes', '0.0001'))
        self.assertIn('"time_was_up": true', self.run_tool('gaps.py', '--minutes', '0.0001', '--json'))
        self.assertNotIn('time was up', self.run_tool('gaps.py', '--minutes', '30'))


class AnotherKind(unittest.TestCase):
    def test_every_kind_becomes_every_other(self):
        for a in KINDS:
            for b in KINDS:
                if a != b:
                    with self.subTest(f'{a} -> {b}'):
                        got = story.story(shop(a), shop(b))
                        self.assertEqual({d['do'] for d in got['commands'].values()}, {'rebuild'})
                        self.assertTrue(got['tests'])
                        self.assertIn('Shirt.colour has another type', ' '.join(got['ask']))
        for a, b in (('text', 'red | blue'), ('red | blue', 'text'), ('count', 'Size')):
            g = gaps.Gaps(shop(a), shop(b))
            g.cases()
            self.assertTrue(all(c['does'] for c in g.each))

    def test_an_input_with_a_choice_of_its_own(self):
        """the field has a choice of its own: that is said, and it is no fault of the checker"""
        text = shop('red | blue').replace('(new Shirt id, colour', '(new Shirt id, colour red | blue')
        self.assertIn('give the input the type of the field', ' '.join(m for lv, _, m in fllc.check_text(text).findings if lv == 'error'))


if __name__ == '__main__':
    unittest.main()
