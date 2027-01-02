#!/usr/bin/env python3
"""What `fll play` and `fll pack` say when an app cannot hold what a test puts there."""
import os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'apptest')]
import shown


class NotHeld(unittest.TestCase):
    """the app said no, as it should, and does not hold what the test had put there: the message says what that can be, once, and not for each test"""
    def test_a_day_that_the_app_cannot_hold(self):
        said = 'refused, and yet Department d1.deputy_from is null, must be 20003'
        test = lambda n, said: ({'id': n, 'given': {'Department': {'d1': {'deputy': None, 'deputy_from': 20003}}}}, 'otherwise', said, [], {})
        with tempfile.TemporaryDirectory() as d:
            with open(path := os.path.join(d, 'a.fll'), 'w', encoding='utf-8') as f:
                f.write('context A\nuses Kernel.Person\nglossary\n  Department: a part.\n    deputy optional Person, deputy_from optional date\ncommands\n'
                        '  close(known department)\n    refuses department.deputy is none as no_deputy  [R1]\n    then department.deputy becomes none  [R2]\n')
            got = shown.unheld(path, [test('1', said), test('2', said), test('3', 'refused as closed, must be accepted')])
            self.assertEqual(shown.unheld(path, [test('3', 'refused as closed, must be accepted')]), [])
        self.assertEqual(got[0], 'Department.deputy_from: the app said no, as it should, and after that does not hold what the test had put there, such as 2024-10-07 (the day 20003) (2 tests)')
        said = ' '.join(got)
        self.assertLess(said.index('the app changes it before it says no: then the app is wrong'), said.index('the spec lacks a guarantee'))
        self.assertNotIn('no rule is broken', said)

    def test_what_the_app_made_is_no_matter_of_holding(self):
        """the test never put it there, so nothing has to be held: the app made it, and said no"""
        with tempfile.TemporaryDirectory() as d:
            with open(path := os.path.join(d, 'a.fll'), 'w', encoding='utf-8') as f:
                f.write('context A\nglossary\n  Entry: a line.\n    amount money\ncommands\n  note(new Entry id, amount)\n    then create Entry id with amount  [N1]\n')
            self.assertEqual(shown.unheld(path, [({'id': '1', 'given': {}}, 'otherwise', 'refused, and yet Entry entry2 should not be made', [], {})]), [])


if __name__ == '__main__':
    unittest.main()
