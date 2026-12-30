#!/usr/bin/env python3
"""drift.py: words and limits that apps have in common. Run: python3 checker/test_drift.py"""
import os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drift

SPEC = """context {name}
{uses}
glossary
  {role} is a Person: someone listed in setting {role_set}.
    p is a {role} means p in {role_set}
  {thing}
settings
  {role_set} [x], {limits}
commands
  open(new Box id, at moment) by {role}
    refuses at > {limit} as late  [B1]
    then create Box id with size = 1  [B2]
"""


def spec(name, thing='Box: a box.\n    size count', limits='unlock_minutes 5', role='Clerk', uses=''):
    return SPEC.format(name=name, thing=thing if thing.startswith('Box') else thing + '\n  Box: a crate for ' + name + '.\n    size count',
                       limits=limits, limit=limits.split()[0], role=role, role_set=role.lower() + 's', uses=uses)


class Drift(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def suite(self, **files):
        for f, text in files.items():
            path = os.path.join(self.root, *f.split('__')) + '.fll'
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w') as h:
                h.write(text)

    def keys(self):
        return [x['key'] for x in drift.look(self.root)[1]]

    def run_it(self, *args):
        return subprocess.run([sys.executable, os.path.join(HERE, 'drift.py'), self.root, *args], capture_output=True, text=True)

    def test_a_limit_with_another_value(self):
        self.suite(a=spec('A', role='Clerk'), b=spec('B', limits='unlock_minutes 15', role='Boss'))
        text, new = drift.report(self.root)
        self.assertIn('| a | `unlock_minutes` **5** | open: refuses at > unlock_minutes as late [B1] (a.fll) |', text)
        self.assertIn('| b | `unlock_minutes` **15** |', text)
        self.assertEqual([x['key'] for x in new if x['key'].startswith('limit')], ['limit unlock_minutes'])

    def test_a_name_that_says_the_same(self):
        self.assertTrue(drift.akin('max_tries', 'tries_max') and drift.akin('disk_alert', 'disk_attention'))
        self.assertFalse(drift.akin('max_days', 'min_days') or drift.akin('max_tries', 'max_rules') or drift.akin('night_ceiling', 'ceiling'))
        self.suite(a=spec('A', limits='max_tries 3'), b=spec('B', limits='tries_max 4', role='Boss'))
        self.assertIn('limit max_tries / tries_max', self.keys())

    def test_two_specs_of_one_app_are_not_two_apps(self):
        self.suite(a=spec('A'), a__more=spec('A.More', limits='unlock_minutes 9'))
        self.assertEqual(self.keys(), [])

    def test_words(self):
        self.suite(a=spec('A', 'Bill: what is owed.\n    amount money, status open | paid'),
                   b=spec('B', 'Bill: a law.\n    pages count, status open | closed', 'x_days 1', 'Boss'),
                   c=spec('C', 'Card: a card.\n    colour text', 'y_days 1', 'Guard'),
                   d=spec('D', 'Card: a post card.\n    street text', 'z_days 1', 'Guest'))
        _, found, chance, _ = drift.look(self.root)
        self.assertEqual([x['why'] for x in found if x['key'] == 'word Bill'], [['another type for status (open | paid; open | closed)']])
        self.assertEqual(chance, ['Card'])

    def test_a_definition_that_names_the_other_app(self):
        self.suite(a=spec('A', 'Card: a card of the bridge.\n    colour text'), finance__bridge=spec('F'))
        self.suite(**{'finance-bridge': spec('B', 'Card: a post card.\n    street text', 'z_days 1', 'Guest')})
        self.assertIn('word Card', self.keys())

    def test_a_word_from_one_owner_does_not_drift(self):
        self.suite(a=spec('A').replace('context A\n', 'context A\npublishes Clerk\n'))
        b = spec('B', limits='x_days 1', uses='uses A\n  A: Clerk').replace('  Clerk is a Person: someone listed in setting clerks.\n    p is a Clerk means p in clerks\n', '')
        self.suite(b=b.replace('clerks [x], ', ''))
        self.assertNotIn('word Clerk', self.keys())
        self.suite(b=spec('B', limits='x_days 1'))
        self.assertIn('word Clerk', self.keys())

    def test_an_answer_holds_until_something_changes(self):
        self.suite(a=spec('A'), b=spec('B', limits='unlock_minutes 15', role='Boss'))
        self.assertEqual(self.run_it('--check').returncode, 1)
        for k in self.keys():
            got = self.run_it('say', k, 'meant', 'two | needs', '--by', 'Ann')
            self.assertEqual(got.returncode, 0, got.stderr)
        got = self.run_it('--check')
        self.assertEqual(got.returncode, 0, got.stdout)
        self.assertIn('| limit unlock_minutes | two \\| needs | Ann |', got.stdout)
        self.suite(b=spec('B', limits='unlock_minutes 20', role='Boss'))
        got = self.run_it('--check')
        self.assertEqual(got.returncode, 1)
        self.assertIn('**Changed since this answer**', got.stdout)
        self.suite(b=spec('B', limits='x_days 20', role='Boss'))
        self.assertIn('Answers without a finding', self.run_it().stdout)

    def test_what_is_asked_wrong(self):
        self.suite(a=spec('A'), b=spec('B', role='Boss'))
        self.assertIn('there is no finding', self.run_it('say', 'limit nothing', 'ask', 'why').stderr)
        self.assertIn('say one of', self.run_it('say', 'limit unlock_minutes', 'maybe', 'why').stderr)
        self.assertNotEqual(self.run_it('say').returncode, 0)
        self.suite(c='context C\nnonsense here\n')
        got = self.run_it()
        self.assertEqual(got.returncode, 1)
        self.assertIn('✗', got.stderr)


if __name__ == '__main__':
    unittest.main()
