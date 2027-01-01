#!/usr/bin/env python3
"""The check of everything itself: it says what it leaves out, does nothing when a word is wrong, and the solver is one of the versions that were tried.
Run: python3 test_everything.py"""
import os, re, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import z3
import check_all


class Everything(unittest.TestCase):
    def run_it(self, *args):
        r = subprocess.run([sys.executable, os.path.join(HERE, 'check_all.py'), *args], capture_output=True, text=True, timeout=20)
        return r.returncode, r.stdout, r.stderr

    def test_help_and_wrong_words_run_nothing(self):
        code, out, _ = self.run_it('--help')
        self.assertEqual((code, 'Every check of this repository' in out, 'reports:' in out), (0, True, False))
        self.assertEqual(self.run_it('--fats')[0], 2)

    def test_what_is_left_out_is_slow_and_is_named(self):
        """a test that is left out of the quick check can fail for weeks before somebody sees it: so few, and named each time"""
        self.assertEqual(check_all.SLOW, ('test_cross.py', 'test_tree.py'))
        line = check_all.left_out(True)
        for name in check_all.SLOW:
            self.assertIn(name, line)
        self.assertIsNone(check_all.left_out(False))

    def test_the_solver_is_one_that_was_tried(self):
        """the same versions everywhere that one is named, and the one in use is among them"""
        said = []
        for name in ('pyproject.toml', 'requirements.txt'):
            with open(os.path.join(ROOT, name), encoding='utf-8') as f:
                said.append(re.search(r'z3-solver>=([\d.]+),<([\d.]+)', f.read()))
        self.assertTrue(all(said), 'a lowest and a highest version')
        self.assertEqual(said[0].groups(), said[1].groups())
        number = lambda v: tuple(int(n) for n in v.split('.'))
        low, high = map(number, said[0].groups())
        self.assertTrue(low <= number(z3.get_version_string()) < high, z3.get_version_string())
        with open(os.path.join(HERE, 'README.md'), encoding='utf-8') as f:
            self.assertIn('z3-solver>=%s,<%s' % said[0].groups(), f.read())


if __name__ == '__main__':
    unittest.main()
