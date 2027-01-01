#!/usr/bin/env python3
"""What was proved of a spec is kept for the next command, and counts only for the same words and the same tools (F36 of self/fll.fll).
Run: python3 test_proved.py"""
import glob, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
from fll import cli

SHARED = '''context Shared
publishes Shop(name, open)

glossary
  Shop: a place that sells.
    name text, open yes/no

commands
  add_shop(new Shop id, name)
    then create Shop id with name, open = yes  [SH1]
'''
APP = cli.START.format(name='Rooms', file='app.fll').replace('uses Kernel.Templates', 'uses Kernel.Templates, Shared\n  Shared: Shop').replace('name text, seats count', 'name text, seats count, at optional Shop')
# runs a tool as a command does, and says on its last line how often the proofs of a whole spec were made
COUNT = '''
import os, sys
sys.path.insert(0, %r)
import fllc
made, run = [0], fllc.Checker.run
def counted(self):
    made[0] += not self.w.light if hasattr(self.w, 'light') else not self.light
    return run(self)
fllc.Checker.run = counted
name = sys.argv[1]; sys.argv = sys.argv[1:]
tool = __import__(name)
code = 0
try:
    code = tool.main(*([sys.argv[1:]] if name == 'storypage' else []))
except SystemExit as e:
    code = e.code
print('PROVED', made[0], 'END', code or 0)
''' % HERE


class Proved(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir, self.keep = t.name, os.path.join(t.name, 'keep')
        self.write('shared.fll', SHARED)
        self.write('app.fll', APP)
        done = subprocess.run([sys.executable, '-m', 'fll', 'new', 'ONE.fli', 'app.fll'], cwd=self.dir, capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def write(self, name, text):
        with open(os.path.join(self.dir, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def run_(self, *args, keep=None):
        """(how many specs were proved, what the tool said, how it ended)"""
        got = subprocess.run([sys.executable, '-c', COUNT, *args], cwd=self.dir, capture_output=True, text=True, env={**os.environ, 'XDG_CACHE_HOME': keep or self.keep})
        self.assertIn('PROVED', got.stdout, got.stderr)
        said, _, last = got.stdout.rpartition('PROVED ')
        return int(last.split()[0]), said + got.stderr, last.split()[2]

    def test_the_next_command_proves_nothing_again(self):
        first = self.run_('gaps', 'app.fll', 'ONE.fli')
        again = self.run_('gaps', 'app.fll', 'ONE.fli')
        self.assertEqual(first[0], 2, 'before the story, and after it')
        self.assertEqual(again[0], 0)
        self.assertEqual(first[1:], again[1:])
        self.assertEqual(self.run_('unsaid', 'app.fll', 'ONE.fli')[0], 0)
        self.assertEqual(self.run_('story', 'app.fll', 'ONE.fli')[0], 0)
        self.assertEqual(self.run_('storypage', 'app.fll', 'ONE.fli', '-o', 'one.html')[0], 0)

    def test_what_check_proved_counts_too_and_check_proves_every_time(self):
        for _ in range(2):
            self.assertEqual(self.run_('fllc', 'app.fll')[0], 1)
        self.assertEqual(self.run_('gaps', 'app.fll', 'ONE.fli')[0], 1, 'only the spec after the story')

    def test_other_words_are_proved_again(self):
        self.run_('gaps', 'app.fll', 'ONE.fli')
        self.write('app.fll', APP.replace('people ≤ room.seats', 'people < room.seats'))
        self.assertEqual(self.run_('gaps', 'app.fll', 'ONE.fli')[0], 2)

    def test_other_words_in_a_spec_that_it_builds_on(self):
        self.run_('gaps', 'app.fll', 'ONE.fli')
        self.write('shared.fll', SHARED.replace('open yes/no', 'open opened | shut').replace('open = yes', 'open = opened'))
        self.assertEqual(self.run_('gaps', 'app.fll', 'ONE.fli')[0], 2)

    def test_what_is_damaged_or_may_not_be_kept_is_proved_again(self):
        good = self.run_('gaps', 'app.fll', 'ONE.fli')
        kept = [f for f in glob.glob(f'{self.keep}/**', recursive=True) if os.path.isfile(f)]
        self.assertEqual(len(kept), 2)
        for text in ('', '{"a": 1}', '[["ok", "P3"]]', '[1, 2'):
            for f in kept:
                with open(f, 'w', encoding='utf-8') as h:
                    h.write(text)
            self.assertEqual(self.run_('gaps', 'app.fll', 'ONE.fli'), good, text)
        self.write('file', '')
        self.assertEqual(self.run_('gaps', 'app.fll', 'ONE.fli', keep=os.path.join(self.dir, 'file')), good)

    def test_other_tools_or_another_solver(self):
        import fllc
        from core import proved
        spec = fllc.Spec(APP, os.path.join(self.dir, 'app.fll'))
        name = proved.place(spec)
        self.assertEqual(name, proved.place(fllc.Spec(APP, os.path.join(self.dir, 'app.fll'))))
        for what in ('tools', 'solver'):
            was = getattr(proved, what)
            setattr(proved, what, lambda: 'another one')
            try:
                self.assertNotEqual(proved.place(spec), name, what)
            finally:
                setattr(proved, what, was)
        self.assertNotEqual(proved.place(spec, without={'I1'}), name)

    def test_a_mistake_is_found_every_time(self):
        self.write('app.fll', APP.replace("    requires people ≤ room.seats else too_small                              [B2]\n", ''))
        first = self.run_('gaps', 'app.fll', 'ONE.fli')
        self.assertEqual(first[1:], self.run_('gaps', 'app.fll', 'ONE.fli')[1:])
        self.assertEqual(first[2], '1')

    def test_old_ones_go(self):
        """the folder does not grow for ever"""
        from core import proved
        folder = os.path.join(self.dir, 'many')
        os.makedirs(folder)
        for n in range(proved.MOST + 20):
            self.write(f'many/{n:04}.json', '[]')
            os.utime(os.path.join(folder, f'{n:04}.json'), (n + 1, n + 1))
        proved.tidy(folder)
        left = sorted(os.listdir(folder))
        self.assertEqual((len(left), left[0]), (proved.MOST, '0020.json'))

    def test_the_command_that_checks_leaves_what_it_found(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'a.fll'), 'w', encoding='utf-8') as f:
                f.write(cli.START.format(name='Rooms', file='a.fll'))
            run = lambda *a: subprocess.run([sys.executable, '-m', 'fll', *a], capture_output=True, text=True, cwd=d, env={**os.environ, 'PYTHONPATH': ROOT, 'XDG_CACHE_HOME': d})
            self.assertEqual(run('check', 'a.fll').returncode, 0)
            kept = glob.glob(os.path.join(d, 'fll', 'proved', '*.json'))
            self.assertEqual(len(kept), 1)
            with open(kept[0], 'w', encoding='utf-8') as f:         # damaged, and so deep that reading it goes wrong in another way
                f.write('[' * 200000)
            said = run('same', 'a.fll', 'a.fll')
            self.assertNotIn('nested too deep', said.stdout + said.stderr)
            self.assertEqual(said.returncode, 0, said.stdout + said.stderr)


if __name__ == '__main__':
    unittest.main()
