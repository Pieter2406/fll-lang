#!/usr/bin/env python3
"""`fll guide` (../fll/guide.py): whoever installed FLL can read all of it there, and no tool sends anybody to a file that is not installed (F29)."""
import ast, glob, os, re, subprocess, sys, tempfile, tomllib, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
from fll import cli, guide
import grammar, increments
from rulebook import briefs


def fll(*args, cwd=None):
    r = subprocess.run([sys.executable, '-m', 'fll', *args], capture_output=True, text=True, cwd=cwd, env={**os.environ, 'PYTHONPATH': ROOT})
    return r.returncode, r.stdout, r.stderr


class Guide(unittest.TestCase):
    def test_all_of_them_are_there(self):
        code, said, _ = fll('guide')
        self.assertIn('checker/scale.md', [file for file, *_ in guide.GUIDES.values()], 'the README sends people there')
        self.assertEqual(code, 0)
        for name in guide.GUIDES:
            with self.subTest(name):
                self.assertIn(f'fll guide {name} ', said)
                code, text, wrong = fll('guide', name)
                self.assertEqual((code, wrong), (0, ''))
                self.assertGreater(len(text), 300)

    def test_nothing_leads_out_of_the_box(self):
        """no link to a file of the repository, and every tool by the name that is typed"""
        for name in set(guide.GUIDES) - set(guide.ALONE):
            with self.subTest(name):
                text = fll('guide', name)[1]
                self.assertEqual(re.findall(r'\]\((?!https?:)[^)]*\)', text), [])
                self.assertEqual(re.findall(r'(?:language|increments)-v[\d.]+md|CONTRACT\.md|python3 checker/\S+|python3 apptest/\S+', text), [])
                for named in re.findall(r'`fll guide ([\w-]+)', text):
                    self.assertIn(named, guide.GUIDES)

    def test_who_begins_finds_where(self):
        """with nothing there yet, and with a service that is there: each page names the other, and every command on them exists"""
        tools = set(re.findall(r'(?m)^  (\w+) {2,}', fll('--help')[1])) | {'check'}
        for name, other in (('new', 'existing'), ('existing', 'new')):
            code, text, _ = fll('guide', name)
            self.assertEqual(code, 0, name)
            self.assertIn(f'fll guide {other}', text)
            self.assertEqual(set(re.findall(r'(?m)(?:^|`)fll (\w+)', text)) - tools, set())

    def test_its_example_is_right(self):
        """the rule with codes of your own is the first that a new team takes over"""
        with open(os.path.join(ROOT, 'apptest', 'new-service.md'), encoding='utf-8') as f:
            shown = re.findall(r'(?ms)^  ```\n(.*?)^  ```', f.read())
        with tempfile.TemporaryDirectory() as d:
            with open(path := os.path.join(d, 'a.fll'), 'w', encoding='utf-8') as f:
                f.write('context Purchasing\nuses Kernel.Person\n\n' + re.sub(r'(?m)^  ', '', shown[0]))
            code, said, _ = fll('check', path)
            self.assertEqual(code, 0, said)

    def test_it_is_what_the_repository_says(self):
        with open(os.path.join(ROOT, 'language-v0.4.md'), encoding='utf-8') as f:
            whole = f.read()
        for part in ('**The opposite', '## 2. A spec file', '**No circles (T0, built in):**', '| P9 |'):
            self.assertEqual(part in whole, part in fll('guide', 'language')[1], part)
        self.assertIn('requires <condition> [if <condition>]', fll('guide', 'language')[1])

    def test_one_part(self):
        two = fll('guide', 'language', '2')[1]
        self.assertTrue(two.startswith('## 2. '))
        self.assertEqual(len(re.findall(r'(?m)^## ', two)), 1)
        with open(os.path.join(ROOT, 'language-v0.4.md'), encoding='utf-8') as f:
            if 'v0.3 and v0.4 side by side' in f.read():                     # the public text has no old notation to tell of
                self.assertTrue(fll('guide', 'language', 'v0.3')[1].split('\n')[0].endswith('v0.3 and v0.4 side by side'))
        self.assertTrue(fll('guide', 'language', 'meaning')[1].startswith('## 4. Meaning'))

    def test_what_is_not_there(self):
        for args in (('nope',), ('language', '99'), ('example', '2'), ('language', '2', '3')):
            code, said, wrong = fll('guide', *args)
            self.assertEqual((code, said, wrong[:1]), (2, '', '✗'), args)

    def test_the_example_can_be_kept_and_works(self):
        with tempfile.TemporaryDirectory() as d:
            for name, file in (('example', 'docking.fll'), ('example-story', 'DOCK-7.fli')):
                with open(os.path.join(d, file), 'w', encoding='utf-8') as f:
                    f.write(fll('guide', name)[1])
            self.assertEqual(fll('check', 'docking.fll', cwd=d)[0], 0)
            code, said, _ = fll('story', 'docking.fll', 'DOCK-7.fli', cwd=d)
            self.assertEqual(code, 0)
            self.assertNotIn('was not written on', said)

    def test_it_is_installed(self):
        """each file that a guide shows, or that an AI gets to build from, goes along to the place where it is looked for"""
        with open(os.path.join(ROOT, 'pyproject.toml'), 'rb') as f:
            wheel = tomllib.load(f)['tool']['hatch']['build']['targets']
        along = wheel['wheel']['force-include']
        for file in [f for f, _, _ in guide.GUIDES.values()] + [os.path.relpath(briefs.CONTRACT, ROOT)]:
            with self.subTest(file):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, file)))
                whole = '/' + file.split('/')[0] in wheel['wheel']['include']
                self.assertTrue(whole or along.get(file) == 'fll/' + file, 'not in the wheel')
                self.assertTrue(any(('/' + file).startswith(i) for i in wheel['sdist']['include']), 'not in the sdist')

    def test_tools_name_a_command_to_read_on(self):
        """a file that is not installed is never the place to read on: what the tools say names `fll guide …`"""
        files = re.compile(r'(?:language|increments)-v[\d.]+md(?!, section \d: fll guide language (?:v0\.3|\d))|grammar/fll\.grammar|CONTRACT\.md')
        for path in glob.glob(os.path.join(ROOT, 'checker', '**', '*.py'), recursive=True) + glob.glob(os.path.join(ROOT, 'apptest', '*.py')):
            if os.path.basename(path).startswith('test_'):
                continue
            with open(path, encoding='utf-8') as f:
                tree = ast.parse(f.read())
            docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)}
            said = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and files.search(n.value)]
            self.assertEqual([s for s in said if s not in (briefs.POINTER, 'CONTRACT.md')], [], path)      # (a part of a path)


if __name__ == '__main__':
    unittest.main()
