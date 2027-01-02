#!/usr/bin/env python3
"""No tool breaks down at its user, and the number that it ends with says what a pipeline must know: 0 nothing wrong, 1 something to mend or to decide,
2 the tool could not do its work (F23 of self/fll.fll). Every tool is called on every sort of file that it cannot use."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest
from multiprocessing.pool import ThreadPool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
from fll import cli

# every tool that reads a spec, a story or both: S is where the bad spec goes, F where the bad story goes
ON_SPEC = ['grammar S', 'check S', 'check --all S', 'tidy S', 'tidy --look S', 'read S', 'examples gen S', 'examples check S', 'answers S', 'missing S app.fll', 'missing app.fll S', 'optimize S',
           'gaps S ONE.fli', 'unsaid S ONE.fli', 'page S ONE.fli -o p.html', 'story S ONE.fli', 'same S app.fll', 'same app.fll S', 'toggles S ONE.fli', 'increments hash S',
           'increments gate S ONE.fli', 'increments apply S ONE.fli -o n.fll', 'play S -- true', 'pack S out -- true', 'bug S --start book', 'view S -o v.html', 'map S -o m.html',
           'board S ONE.fli -o b.html', 'new TWO.fli S', 'flow --start Rooms.book S', 'dotnet S -o net', 'java S -o jav']
ON_STORY = ['read app.fll F', 'answers app.fll F', 'gaps app.fll F', 'unsaid app.fll F', 'page app.fll F -o p.html', 'story app.fll F', 'toggles app.fll F', 'increments gate app.fll F',
            'increments apply app.fll F -o n.fll', 'board app.fll F -o b.html', 'rules pick . F', 'bug app.fll F']
# a file that cannot be written
NOWHERE = ['read app.fll -o gone/x.md', 'page app.fll ONE.fli -o gone/x.html', 'story app.fll ONE.fli -o app.fll', 'increments apply app.fll ONE.fli -o gone/n.fll', 'view app.fll -o gone/v.html',
           'board app.fll ONE.fli -o gone/b.html', 'toggles app.fll T.fli -o gone/t.fll', 'new gone/x.fll', 'bug app.fll --start book -o gone/b.json', 'examples gen shut/app.fll', 'flow --start App.book app.fll -o gone/x.flow.json']
# words that no tool knows
WRONG = ['nosuch', 'optimize app.fll --json', 'grammar --nosuch app.fll', 'check --nosuch app.fll', 'tidy --nosuch app.fll', 'read --nosuch app.fll', 'examples nosuch app.fll', 'missing app.fll', 'optimize', 'gaps app.fll', 'unsaid app.fll',
         'gaps app.fll ONE.fli --minutes soon', 'page app.fll', 'story app.fll', 'same app.fll', 'toggles app.fll', 'increments nosuch app.fll', 'increments gate app.fll', 'rules nosuch', 'play app.fll', 'pack app.fll',
         'drift gone', 'drift app.fll', 'bug app.fll', 'view --nosuch', 'map', 'board', 'new', 'new app', 'new ONE.fli', 'play app.fll -- nosuchprogram', 'play app.fll -- true', 'pack app.fll out -- true', 'flow', 'flow app.fll', 'flow gone.flow.json', 'flow --start App.nosuch app.fll', 'dotnet app.fll', 'dotnet app.fll -o net --name 9', 'java app.fll', 'java app.fll -o jav --name 9', 'java app.fll -o jav --release 8']


class Ends(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.dir = t.name
        cls.at = staticmethod(lambda name: os.path.join(t.name, name))
        cls.run_('new app.fll')
        cls.run_('new ONE.fli app.fll')
        with open(cls.at('ONE.fli'), encoding='utf-8') as f:
            one = f.read()
        with open(cls.at('T.fli'), 'w', encoding='utf-8') as f:
            f.write(one.replace('\n', '\n  toggle beta\n', 1).replace('increment ONE', 'increment T'))
        with open(cls.at('bytes'), 'wb') as f:
            f.write(b'context X\n\xff\xfe\x00\xb2')
        os.mkdir(cls.at('folder'))
        os.mkdir(cls.at('shut'))
        with open(cls.at('app.fll'), encoding='utf-8') as f:
            cls.app = f.read()
        with open(cls.at('shut/app.fll'), 'w', encoding='utf-8') as f:
            f.write(cls.app)
        os.mkdir(cls.at('shut/app.examples.json'))                       # a folder where the file must come (a test may run as root, who may write anywhere)
        for ends, name in (('.fll', 'bytes'), ('.fli', 'bytes')):
            os.link(cls.at(name), cls.at(name + ends))
        os.mkdir(cls.at('folder.fll'))
        os.mkdir(cls.at('folder.fli'))

    @classmethod
    def run_(cls, line):
        r = subprocess.run([sys.executable, '-m', 'fll', *line.split()], capture_output=True, text=True, cwd=cls.dir, env={**os.environ, 'PYTHONPATH': ROOT}, timeout=120)
        return line, r.returncode, r.stdout, r.stderr

    def ends(self, lines, code, words=lambda line: ''):
        with ThreadPool(4) as pool:
            for line, got, out, err in pool.imap(self.run_, lines):
                with self.subTest(line):
                    self.assertNotIn('Traceback', out + err)
                    self.assertNotIn('Errno', out + err)
                    self.assertEqual(got, code, out[-300:] + err[-300:])
                    self.assertIn(words(line), out + err)
                    self.assertLess(len(out + err), 6000)

    def test_a_file_that_is_not_there(self):
        self.ends([l.replace('S', 'gone.fll', 1) for l in ON_SPEC], 2, lambda l: 'gone.fll')
        self.ends([l.replace('F', 'gone.fli', 1) for l in ON_STORY], 2, lambda l: 'gone.fli')

    def test_a_name_that_is_almost_right(self):
        """the file that is there is named, and a folder is no spec: `fll ci` takes that"""
        for line, says in (('check ap.fll', 'Did you mean app.fll?'), ('check App.flll', 'Did you mean app.fll?'), ('gaps app.fll ONN.fli', 'Did you mean ONE.fli?'), ('read shut/ap.fll', 'Did you mean shut/app.fll?'),
                           ('check app', 'Did you mean app.fll?'), ('new TWO.fli ap.fll', 'Did you mean app.fll?'),
                           ('check folder', 'folder is a folder'), ('check .', 'fll ci .'), ('check shut', 'fll ci shut'), ('tidy shut', 'fll ci shut'), ('gaps shut ONE.fli', 'fll ci shut')):
            with self.subTest(line):
                _, code, out, err = self.run_(line)
                self.assertEqual(code, 2)
                self.assertIn(says, out + err)
        os.makedirs(self.at('my specs'), exist_ok=True)
        r = subprocess.run([sys.executable, '-m', 'fll', 'read', 'my specs'], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertIn("To check all specs in it: fll ci 'my specs'", r.stderr)
        self.assertNotIn('fll ci', ''.join(self.run_('read app.fll -o folder')[2:]))
        for line in ('check zzz.fll', 'read gone/x.fll', 'read app.fll -o gone/x.md'):
            self.assertNotIn('Did you mean', ''.join(self.run_(line)[2:]))

    def test_a_folder(self):
        self.ends([l.replace('S', 'folder.fll', 1) for l in ON_SPEC if not l.startswith('missing app')], 2, lambda l: 'folder.fll')
        self.ends([l.replace('F', 'folder.fli', 1) for l in ON_STORY], 2, lambda l: 'folder.fli')

    def test_a_file_that_is_no_text(self):
        self.ends([l.replace('S', 'bytes.fll', 1) for l in ON_SPEC], 2, lambda l: 'bytes.fll: it is no text')
        self.ends([l.replace('F', 'bytes.fli', 1) for l in ON_STORY], 2, lambda l: 'bytes.fli: it is no text')

    def test_a_place_that_cannot_be_written(self):
        self.ends(NOWHERE, 2, lambda l: 'shut/app.examples.json' if 'shut' in l else 'app.fll' if l.endswith('app.fll') else 'gone/')

    def test_a_story_in_the_place_of_a_spec(self):
        self.ends(['adapter ONE.fli -o a.py', 'optimize ONE.fli', 'examples gen ONE.fli'], 1, lambda l: 'ONE.fli is a story, not a spec')

    def test_a_wrong_command(self):
        """what stands behind it is no fault of the spec, and what is told is how to type it, as it is typed here"""
        self.ends(WRONG, 2)
        for line in ('same app.fll', 'gaps app.fll', 'story app.fll', 'rules nosuch', 'play app.fll', 'drift gone', 'increments nosuch app.fll'):
            _, _, out, err = self.run_(line)
            self.assertIn(f'  fll {line.split()[0]} ', out + err)
            self.assertNotIn('python3', out + err)

    def test_something_to_mend(self):
        """a spec that is wrong is no fault of the tool: 1"""
        with open(self.at('wrong.fll'), 'w', encoding='utf-8') as f:
            f.write(re.sub(r'(?m)^.*\[B2\]\n', '', self.app))
        self.ends(['check wrong.fll', 'check --all wrong.fll', 'gaps wrong.fll ONE.fli', 'story wrong.fll ONE.fli', 'same app.fll wrong.fll', 'optimize wrong.fll'], 1)
        with open(self.at('noline.fll'), 'w', encoding='utf-8') as f:
            f.write(self.app.replace('requires people', 'if people'))
        self.ends(['grammar noline.fll', 'check noline.fll', 'read noline.fll', 'tidy noline.fll', 'gaps noline.fll ONE.fli', 'optimize noline.fll', 'examples gen noline.fll', 'view noline.fll -o v.html'], 1)
        self.ends(['examples gen app.fll'], 0)
        with open(self.at('app.examples.json'), encoding='utf-8') as f:
            said = f.read()
        with open(self.at('wrong.examples.json'), 'w', encoding='utf-8') as f:
            f.write(said.replace('"proposed"', '"approved"'))
        self.ends(['examples check wrong.fll'], 1)                        # an example that a person approved comes out otherwise now

    def test_nested_too_deep(self):
        with open(self.at('deep.fll'), 'w', encoding='utf-8') as f:
            f.write(self.app.replace('people ≤ room.seats', '(' * 3000 + 'people ≤ room.seats' + ')' * 3000, 1))
        self.ends(['grammar deep.fll', 'check deep.fll', 'read deep.fll', 'tidy deep.fll', 'gaps deep.fll ONE.fli'], 2, lambda l: 'brackets')

    def fault(self, code):
        """a tool of which the inside is spoiled: `code` runs in the middle of it"""
        spoiled = '\n'.join([f'import sys; sys.path.insert(0, {HERE!r}); sys.argv = ["plainly.py", "app.fll"]', 'import plainly, core.checker, core.patience, os',
                             'def dead(n): os.kill(os.getpid(), 9)', f'def run(self): {code}', 'core.checker.Checker.run = run', 'sys.exit(plainly.main(sys.argv[1:]))'])
        return subprocess.run([sys.executable, '-c', spoiled], capture_output=True, text=True, cwd=self.dir, timeout=60)

    def test_what_somebody_did_to_the_files_beside_a_spec(self):
        """by hand, and not quite right: that is not a fault of the tool"""
        with tempfile.TemporaryDirectory() as folder:
            at = lambda name: os.path.join(folder, name)
            def put(name, text):
                with open(at(name), 'w', encoding='utf-8') as f:
                    f.write(text)
            for name in ('app.fll', 'ONE.fli'):
                shutil.copy(self.at(name), folder)
            run = lambda line: subprocess.run([sys.executable, '-m', 'fll', *line.split()], capture_output=True, text=True, cwd=folder, env={**os.environ, 'PYTHONPATH': ROOT})
            run('examples gen app.fll')
            with open(at('app.examples.json'), encoding='utf-8') as f:
                made = json.load(f)
            put('app.examples.json', json.dumps([{**made[0], 'id': 'book-too-late', 'status': 'approved'}, *made[1:]]))
            r = run('examples gen app.fll')
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(at('app.examples.json'), encoding='utf-8') as f:
                self.assertIn('book-too-late', f.read())
            for odd in ('null', '{}', '[null]', '[{}]', '{"a":'):
                put('app.examples.json', odd)
                put('app.history.json', odd)
                for line in ('examples gen app.fll', 'examples approve app.fll', 'increments apply app.fll ONE.fli', 'increments revert app.fll ONE.fli', 'board app.fll ONE.fli -o b.html'):
                    with self.subTest(line + ' ' + odd):
                        r = run(line)
                        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                        self.assertNotIn('Traceback', r.stdout + r.stderr)
                        self.assertRegex(r.stdout + r.stderr, r'app\.(examples|history)\.json')
                        with open(at('app.examples.json'), encoding='utf-8') as f:
                            self.assertEqual(f.read(), odd)

    def test_nothing_to_look_at(self):
        with tempfile.TemporaryDirectory() as folder:
            self.ends([f'drift {folder}'], 2, lambda line: 'no spec')
        self.ends(['answers --bogus app.fll'], 2)

    def test_a_fault_of_its_own(self):
        """one line for who uses it, and a file for who mends it"""
        for code, name in (('{}["no such key"]', 'KeyError'), ('1 / 0', 'ZeroDivisionError'), ('assert False', 'AssertionError')):
            with self.subTest(name):
                r = self.fault(code)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertNotIn('Traceback', r.stdout + r.stderr)
                self.assertIn('a fault in FLL itself', r.stderr)
                self.assertIn('Nothing was decided', r.stderr)
                path = re.search(r'\S+\.txt', r.stderr)[0]
                with open(path, encoding='utf-8') as f:
                    said = f.read()
                os.remove(path)
                for word in ('Traceback', name, 'plainly.py app.fll', cli.__version__, 'z3'):
                    self.assertIn(word, said)

    def test_a_helper_that_is_killed(self):
        """a system that is short of memory kills one of the processes that work side by side: the tool may not wait for it for ever"""
        r = self.fault('core.patience.EVERY = 1; core.patience.spread("trying", dead, [1, 2, 3], how="fork")')
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('memory', r.stderr)

    def test_stopped_by_hand(self):
        r = self.fault('raise KeyboardInterrupt')
        self.assertEqual((r.returncode, r.stderr), (130, ''))


if __name__ == '__main__':
    unittest.main()
