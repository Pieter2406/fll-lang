#!/usr/bin/env python3
"""The `fll` command (../fll/): it knows every tool it names, hands on what follows, and what somebody does wrong is told in a line."""
import ast, fnmatch, glob, os, re, subprocess, sys, tempfile, tomllib, unittest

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

    def test_the_help_of_a_command_is_short(self):
        """what it is for, what to type, what comes next; every word that is typed there is one the tool itself speaks of"""
        for tools in cli.TOOLS.values():
            for name, (path, _) in tools.items():
                with self.subTest(name):
                    said = self.fll(name, '--help')[1]
                    self.assertLess(len(said.split('\n')), 13)
                    self.assertRegex(said, rf'(?m)^  fll {name} ')
                    self.assertIn('\nThen: ', said)
                    self.assertNotRegex(said, r'\w\.py\b|\(Q\d|[Ii]ncrement ')
                    whole = self.fll(name, '--help', '--all')[1]
                    self.assertGreater(len(whole), len(said) if path else 40)
                    for typed in re.findall(rf'(?m)^  (fll {name} .*?)   ', said):
                        for word in re.findall(r'(?<= )--?[a-z]+|(?<=^fll {0} )[a-z]+(?= )'.replace('{0}', name), typed.partition(' -- ')[0]):
                            self.assertIn(word, whole)
        self.assertEqual(self.fll('gaps'), (2, self.fll('gaps', '--help')[1]))     # nothing behind it: the same help

    def test_the_first_line_to_type_stands_in_the_overview(self):
        self.assertIn('First time? fll new my-app.fll', self.fll()[1])

    def test_the_version(self):
        self.assertEqual(self.fll('--version'), (0, f'fll {__version__}\n'))
        with open(os.path.join(ROOT, 'CHANGELOG.md'), encoding='utf-8') as f:
            self.assertEqual(re.search(r'(?m)^## (\S+)', f.read()).group(1), __version__)

    def test_a_first_spec(self):
        self.assertEqual(self.fll('new', 'my-app.fll')[0], 0)
        code, said = self.fll('check', 'my-app.fll')
        self.assertEqual((code, said.split('\n')[0]), (0, '✓ my-app.fll: no mistakes found'), said)
        self.assertNotIn('Worth a look', said)
        code, said = self.fll('check', '--all', 'my-app.fll')
        self.assertEqual(code, 0, said)
        self.assertIn('0 errors, 0 warnings', said)
        self.assertIn('context MyApp', said)
        self.assertIn('File exists', self.fll('new', 'my-app.fll')[1])       # what is there stays
        self.assertEqual(self.fll('new', 'my-app.fll')[0], 2)
        self.assertEqual(self.fll('new', '12.fll')[0], 0)
        self.assertEqual(self.fll('check', '12.fll')[0], 0)
        self.assertEqual(self.fll('new', 'my-app')[0], 2)

    def test_a_first_story(self):
        """from a first spec to a first story without help: it is a story that works, on the spec as it is"""
        self.fll('new', 'my-app.fll')
        code, said = self.fll('new', 'ROOM-1.fli', 'my-app.fll', 'Rooms can be "checked"')
        self.assertEqual(code, 0, said)
        self.assertIn('fll gaps my-app.fll ROOM-1.fli', said)
        code, said = self.fll('gaps', 'my-app.fll', 'ROOM-1.fli')
        self.assertEqual(code, 0, said)
        self.assertIn('Room A gets checked: yes (was: no)', said)
        self.assertNotIn('was not written on', said)
        code, said = self.fll('story', 'my-app.fll', 'ROOM-1.fli')
        self.assertEqual(code, 0, said)
        self.assertIn("ROOM-1: Rooms can be 'checked'\n\nTo build\n", said)
        with open(os.path.join(self.dir, 'ROOM-1.fli'), encoding='utf-8') as f:
            written = f.read()
        self.assertEqual(self.fll('new', 'ROOM-1.fli', 'my-app.fll')[0], 2)                  # what is there stays
        with open(os.path.join(self.dir, 'ROOM-1.fli'), encoding='utf-8') as f:
            self.assertEqual(f.read(), written)
        for args, words in ((['A.fli'], 'name that too'), (['1.fli', 'my-app.fll'], 'starts with a letter'), (['A.fli', 'gone.fll'], 'gone.fll'), (['gone/A.fli', 'my-app.fll'], 'gone/A.fli')):
            code, said = self.fll('new', *args)
            self.assertEqual((code, words in said), (2, True), said)

    def test_a_first_story_on_any_spec(self):
        """also when an id or a name is taken, and when nothing in the spec can get a field"""
        for spec in ('docking', 'leave', 'room-booking', 'screen-parts'):
            with self.subTest(spec):
                path = os.path.join(ROOT, 'examples', spec + '.fll')
                self.assertEqual(self.fll('new', f'{spec}/S-1.fli', path)[0], 2)              # no such folder
                self.assertEqual(self.fll('new', f'{spec}.fli', path)[0], 0)
                code, said = self.fll('unsaid', path, f'{spec}.fli')
                self.assertEqual(code, 0, said)
                self.assertNotIn('was not written on', said)

    def test_a_story_on_another_version(self):
        """a story that was written on another version of the spec is read, and that is said"""
        self.fll('new', 'a.fll')
        self.fll('new', 'S-1.fli', 'a.fll')
        with open(os.path.join(self.dir, 'a.fll'), 'a', encoding='utf-8') as f:
            f.write('# one line more\n')
        code, said = self.fll('unsaid', 'a.fll', 'S-1.fli')
        self.assertEqual(code, 0, said)
        self.assertIn('S-1 was not written on this version of a.fll', said)
        self.assertIn('then write ', said)

    def test_stories_side_by_side(self):
        """two stories that were both written on the spec after the first one: neither is on another version"""
        sys.path.insert(0, os.path.join(ROOT, 'checker'))
        import increments
        self.fll('new', 'a.fll')
        self.fll('new', 'A-1.fli', 'a.fll')
        with open(os.path.join(self.dir, 'a.fll'), encoding='utf-8') as f:
            after = increments.apply(f.read(), increments.load(os.path.join(self.dir, 'A-1.fli')))[0]
        for n in ('B-1', 'C-1'):
            with open(os.path.join(self.dir, n + '.fli'), 'w', encoding='utf-8') as f:
                f.write(f'increment {n} for story "x", based on {increments.spec_hash(after)}\n  add field to Room: note_{n[0].lower()} text\n')
        code, said = self.fll('unsaid', 'a.fll', 'A-1.fli', 'B-1.fli', 'C-1.fli')
        self.assertEqual(code, 0, said)
        self.assertNotIn('! C-1', said)

    def test_a_title_over_two_lines(self):
        self.fll('new', 'a.fll')
        self.assertEqual(self.fll('new', 'S-1.fli', 'a.fll', 'Rooms\n are "checked"')[0], 0)
        code, said = self.fll('story', 'a.fll', 'S-1.fli')
        self.assertEqual(code, 0, said)
        self.assertIn("S-1: Rooms are 'checked'\n", said)

    def test_what_goes_wrong(self):
        for args, code, words in ((['nope'], 2, 'no command "nope"'), (['check', 'gone.fll'], 2, 'gone.fll: No such file'), (['check'], 2, 'fll check'),
                                  (['check', os.path.join(ROOT, 'examples', 'docking.DOCK-7.fli')], 2, 'is a story, not a spec'),
                                  (['story', DOCKING, 'gone.fli'], 2, 'gone.fli'), (['play', DOCKING, '--', 'no-such-program'], 2, 'does not start'),
                                  (['pack', DOCKING, 'new', '--', 'no-such-program'], 2, 'does not start')):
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

    def test_what_is_installed_is_whole(self):
        """no tool that goes along takes something from a file that `pyproject.toml` leaves out: here it would work, and not after `pip install`"""
        with open(os.path.join(ROOT, 'pyproject.toml'), 'rb') as f:
            out = tomllib.load(f)['tool']['hatch']['build']['exclude']
        left_out = lambda name: any(fnmatch.fnmatch(name, o) for o in out)
        missed = []
        for path in glob.glob(os.path.join(ROOT, 'checker', '**', '*.py'), recursive=True) + glob.glob(os.path.join(ROOT, 'apptest', '*.py')) \
                + glob.glob(os.path.join(ROOT, 'viz', '*.py')):
            if left_out(os.path.basename(path)):
                continue
            with open(path, encoding='utf-8') as f:
                nodes = list(ast.walk(ast.parse(f.read())))
            names = [a.name for n in nodes if isinstance(n, ast.Import) for a in n.names] + [n.module for n in nodes if isinstance(n, ast.ImportFrom) and n.module]
            missed += [(os.path.relpath(path, ROOT), n) for n in names if left_out(n.split('.')[0] + '.py')]
        self.assertEqual(missed, [])

    def test_a_reader_that_stops(self):
        r = subprocess.run(f'"{sys.executable}" -m fll check "{DOCKING}" | head -1', shell=True, capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertNotIn('Traceback', r.stderr)

        for line in ('guide many', 'guide language', 'guide', 'setup --help', ''):       # what `fll` prints itself, and more than fits in a pipe
            with self.subTest(line), subprocess.Popen([sys.executable, '-m', 'fll', *line.split()], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**os.environ, 'PYTHONPATH': ROOT}) as p:
                p.stdout.close()                                                         # nobody reads at all
                self.assertEqual(p.stderr.read().decode(), '')

    @unittest.skipIf(os.name == 'nt', 'a shell of Unix')
    def test_nowhere_to_write(self):
        for line, to, want in (('--version', '>&-', 0), (f'check "{DOCKING}"', '>&-', 0), ('guide language', '>&-', 0), ('nosuch', '2>&-', 2), ('--version', '>/dev/full', 2), ('guide language', '>/dev/full', 2)):
            with self.subTest(line + to):
                if 'full' in to and not os.path.exists('/dev/full'):
                    continue
                r = subprocess.run(f'"{sys.executable}" -m fll {line} {to}', shell=True, capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT})
                self.assertEqual((r.returncode, 'Traceback' in r.stderr), (want, False), r.stderr)

    def test_a_console_that_does_not_know_every_sign(self):
        """Windows gives a program that writes to a file or a pipe an old alphabet: there `fll guide` broke off at its first →"""
        os.mkdir(os.path.join(self.dir, 'repo'))
        for line in ('guide language', 'guide stories', 'guide example', 'setup repo --look', 'new café.fll', 'nosuch', ''):
            with self.subTest(line):
                r = subprocess.run([sys.executable, '-m', 'fll', *line.split()], capture_output=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT, 'PYTHONIOENCODING': 'cp1252'})
                self.assertNotIn(b'Traceback', r.stderr)
                (r.stdout + r.stderr).decode('utf-8')


if __name__ == '__main__':
    unittest.main()
