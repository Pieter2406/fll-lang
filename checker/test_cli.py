#!/usr/bin/env python3
"""The `fll` command (../fll/): it knows every tool it names, hands on what follows, and what somebody does wrong is told in a line."""
import os, re, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from fll import __version__, cli

DOCKING = os.path.join(ROOT, 'examples', 'docking.fll')


class Command(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name

    def fll(self, *args):
        r = subprocess.run([sys.executable, '-m', 'fll', *args], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertNotIn('Traceback', r.stderr)
        return r.returncode, r.stdout + r.stderr

    def test_it_knows_its_tools(self):
        code, said = self.fll()
        self.assertEqual(code, 0)
        for tools in cli.TOOLS.values():
            for name, (path, _) in tools.items():
                self.assertIn(f'  {name} ', said)
                self.assertTrue(os.path.isfile(os.path.join(ROOT, path or 'README.md')), path)
                code, more = self.fll(name, '--help')
                self.assertEqual((code, 'python3 checker' in more), (0, False), name)
                self.assertGreater(len(more), 40, name)

    def test_the_version(self):
        self.assertEqual(self.fll('--version'), (0, f'fll {__version__}\n'))
        with open(os.path.join(ROOT, 'CHANGELOG.md'), encoding='utf-8') as f:
            self.assertEqual(re.search(r'(?m)^## (\S+)', f.read()).group(1), __version__)

    def test_a_first_spec(self):
        self.assertEqual(self.fll('new', 'my-app.fll')[0], 0)
        code, said = self.fll('check', 'my-app.fll')
        self.assertEqual(code, 0, said)
        self.assertIn('0 errors, 0 warnings', said)
        self.assertIn('context MyApp', said)
        self.assertIn('File exists', self.fll('new', 'my-app.fll')[1])       # what is there stays
        self.assertEqual(self.fll('new', 'my-app.fll')[0], 1)
        self.assertEqual(self.fll('new', '12.fll')[0], 0)
        self.assertEqual(self.fll('check', '12.fll')[0], 0)
        self.assertEqual(self.fll('new', 'my-app')[0], 1)

    def test_what_goes_wrong(self):
        for args, code, words in ((['nope'], 2, 'no command "nope"'), (['check', 'gone.fll'], 1, 'cannot be read'), (['check'], 2, 'fll check'),
                                  (['check', os.path.join(ROOT, 'examples', 'docking.DOCK-7.fli')], 1, 'is a story, not a spec'),
                                  (['story', DOCKING, 'gone.fli'], 1, 'gone.fli'), (['play', DOCKING, '--', 'no-such-program'], 1, 'does not start'),
                                  (['pack', DOCKING, 'new', '--', 'no-such-program'], 1, 'does not start')):
            with self.subTest(args):
                got, said = self.fll(*args)
                self.assertEqual(got, code, said)
                self.assertIn(words, said)

    def test_a_help_for_the_adapter_is_not_ours(self):

        self.assertNotIn('Without tests.json', self.fll('play', DOCKING, '--', sys.executable, '--help')[1])

    def test_a_page_of_a_spec(self):
        self.fll('new', 'a.fll')
        for name in ('view', 'map'):
            code, said = self.fll(name, 'a.fll', '-o', name + '.html')
            self.assertEqual(code, 0, said)
            with open(os.path.join(self.dir, name + '.html'), encoding='utf-8') as f:
                self.assertIn('"path": "a.fll"', f.read())

    def test_a_reader_that_stops(self):
        r = subprocess.run(f'"{sys.executable}" -m fll check "{DOCKING}" | head -1', shell=True, capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertNotIn('Traceback', r.stderr)


if __name__ == '__main__':
    unittest.main()
