#!/usr/bin/env python3
"""slice.py: the part of a spec that some commands need. Run: python3 checker/test_slice.py"""
import glob, os, sys, unittest
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
import fllc, rules, slice as cut, story

SHOP = """context Shop
uses Kernel.Person
glossary
  Clerk is a Person: someone listed in setting clerks.
    p is a Clerk means p in clerks
  Shelf: a place in the shop.
    size count
    s is wide means s.size > wide_from
    s is tiny means s.size < 2
  Box: a crate on a Shelf.
    shelf Shelf, size count, status open | shut
  Note: a note on a Box.
    box Box, words text
  Till: where people pay.
    money count
settings
  clerks [ann], wide_from 10, max_size 5, float 100
commands
  put(new Box id, known shelf, size) by Clerk
    refuses size > max_size as too_big  [B1]
    requires shelf is wide else narrow  [B2]
    then create Box id with shelf, size, status open  [B3]
  shut(known box)
    refuses box.status is shut as already  [C1]
    then box.status becomes shut  [C2]
  put, shut
    refuses minute(now) < 60 as night  [D1]
  pay(known till, money count)
    then till.money becomes till.money + money  [E1]
invariants
  I1 functional every Box b: b.size ≤ max_size
axioms
  X1 functional The label that B1 speaks of is Dutch.
  X2 functional The till is green.
"""


def one(job):
    f, c = job
    text = fllc.read_spec(f)
    _, _, why = cut.fitting(text, [c])
    return f, c, why[c]


class Slice(unittest.TestCase):
    def test_what_stays(self):
        small, out = cut.part(SHOP, ['put'])
        for there in ('Box:', 'Shelf:', 'Clerk is a Person:', 'is wide', 'is a Clerk', 'wide_from 10', 'max_size 5', '[B1]', '[D1]', 'I1 functional', 'X1 '):
            self.assertIn(there, small)
        for gone in ('Till:', 'Note:', 'is tiny', 'float', '[C1]', '[E1]', 'X2 ', 'put, shut'):
            self.assertNotIn(gone, small)
        self.assertEqual(out['commands'], ['shut', 'pay'])
        self.assertIn('Left out: 2 commands', small)
        self.assertFalse([m for lv, _, m in fllc.Spec(small).findings if lv == 'error'])

    def test_two_commands_keep_their_shared_rules_once(self):
        small, _ = cut.part(SHOP, ['put', 'shut'])
        self.assertEqual(small.count('[D1]'), 1)
        self.assertIn('put, shut', small)

    def test_two_shared_lines_that_come_to_say_the_same(self):
        text = SHOP.replace('  pay(known till', '  put, shut, pay\n    refuses minute(now) > 1400 as late  [D2]\n  pay(known till')
        small, _, why = cut.fitting(text, ['put', 'shut'])
        self.assertFalse(any(why.values()), why)
        self.assertEqual((small.count('[D1]'), small.count('[D2]'), small.count('\n  put, shut\n')), (1, 1, 1))

    def test_proved(self):
        for cmds in (['put'], ['shut'], ['pay'], ['put', 'pay']):
            small, _, why = cut.fitting(SHOP, cmds)
            self.assertFalse(any(why.values()), why)

    def test_a_part_that_lacks_something_is_not_proved(self):
        small, _ = cut.part(SHOP, ['put'])
        for old, new in (('  refuses size > max_size as too_big  [B1]\n', '\n'), ('wide_from 10', 'wide_from 11'),
                         ('s.size > wide_from', 's.size ≥ wide_from'), ('    refuses minute(now) < 60 as night  [D1]\n', '')):
            self.assertIn(old, small)
            self.assertTrue(cut.proved(SHOP, small.replace(old, new), ['put'])['put'], old)

    def test_a_meaning_with_a_term_of_more_words_in_its_name_stays(self):
        """`slot is within Opening hours`: the checker writes the term as one word, the file as two"""
        f = os.path.join(ROOT, 'examples', 'room-booking.fll')
        self.assertEqual(one((f, 'book'))[2], [])

    def test_unknown_command(self):
        with self.assertRaises(rules.Ask):
            cut.part(SHOP, ['fly'])

    def test_the_same_tests_come_out(self):
        """not by the prover, but by the tests that a builder is judged by"""
        f = os.path.join(ROOT, 'examples', 'pantry.fll')
        text = fllc.read_spec(f)
        c = list(fllc.Spec(text).commands)[0]
        small, _, _ = cut.fitting(text, [c])
        whole, part = (story.tests_of((t, None, c)) for t in (text, small))
        # a mistake gets an example of its own ('shows …') only when the made-up numbers of the others miss it: that is luck
        about = lambda tests: sorted(x['about'] for x in tests if not x['about'].startswith('shows '))
        self.assertEqual(about(whole[1]), about(part[1]))
        self.assertEqual(whole[2], part[2])                    # and the same mistakes are left that no test shows

    def test_every_command_of_the_examples(self):
        """each is proved the same, but those that ask a function that the glossary only names: slice.py says so, and
        then a builder gets the whole spec"""
        jobs = [(f, c) for f in sorted(glob.glob(os.path.join(ROOT, 'examples', '**', '*.fll'), recursive=True))
                for c in fllc.Spec(fllc.read_spec(f), f).commands]
        with Pool(4) as pool:
            bad = [r for r in pool.imap_unordered(one, jobs) if r[2]]
        self.assertEqual({os.path.basename(r[0]) for r in bad}, {'leave.fll'})
        self.assertEqual([why for r in bad for why in r[2] if 'which is not what it was' not in why], [])


if __name__ == '__main__':
    unittest.main()
