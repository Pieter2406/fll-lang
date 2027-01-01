#!/usr/bin/env python3
"""`fll setup` (../fll/setting_up.py): a repository gets a check for its pipeline and a piece for its AI, and what others wrote stays (F30)."""
import os, re, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
from fll import __version__, cli, guide, setting_up

GITHUB, GITLAB = setting_up.GITHUB, setting_up.GITLAB


class Setup(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = os.path.realpath(t.name)
        self.git('init', '-q', '-b', 'main')

    def git(self, *args):
        subprocess.run(['git', *args], cwd=self.dir, check=True, capture_output=True)

    def fll(self, *args, cwd=None):
        r = subprocess.run([sys.executable, '-m', 'fll', *args], capture_output=True, text=True, cwd=cwd or self.dir, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertNotIn('Traceback', r.stderr)
        return r.returncode, r.stdout + r.stderr

    def write(self, name, text, how='utf-8'):
        os.makedirs(os.path.dirname(os.path.join(self.dir, name)), exist_ok=True)
        with open(os.path.join(self.dir, name), 'wb') as f:
            f.write(text.encode(how))

    def files(self):
        out = {}
        for d, inside, names in os.walk(self.dir):
            inside[:] = [i for i in inside if i != '.git']
            for n in names:
                with open(os.path.join(d, n), 'rb') as f:
                    out[os.path.relpath(os.path.join(d, n), self.dir)] = f.read()
        return out

    def test_an_empty_repository(self):
        code, said = self.fll('setup')
        self.assertEqual(code, 0, said)
        there = self.files()
        self.assertEqual(set(there), {GITHUB, 'AGENTS.md'})
        pipeline = there[GITHUB].decode()
        self.assertIn(f'of FLL {__version__}.', pipeline)
        self.assertIn(setting_up.PIPELINE[0], pipeline)
        self.assertIn('      - run: fll ci\n', pipeline)
        self.assertIn('branches: [main]', pipeline)
        self.assertNotRegex(pipeline, r'[{}]')
        self.assertEqual(self.fll('new', 'app.fll')[0], 0)
        self.assertEqual(self.fll('ci')[0], 0)                                               # and what the pipeline runs works

    def test_a_second_time_changes_nothing(self):
        self.fll('setup')
        was = self.files()
        code, said = self.fll('setup')
        self.assertEqual((code, self.files()), (0, was))
        self.assertIn('nothing had to be written', said)

    def test_the_branch_that_is_there(self):
        """a repository without a word of its main branch from elsewhere: the one that is here, and it is said"""
        for name, now, want in (('master', 'master', 'master'), ('trunk', 'trunk', 'trunk'), ('master', 'my-work', 'master'), ('main', 'my-work', 'main')):
            with self.subTest(f'{now} beside {name}'), tempfile.TemporaryDirectory() as d:
                self.dir = d
                self.git('init', '-q', '-b', name)
                self.git('-c', 'user.name=a', '-c', 'user.email=a@b.c', 'commit', '-q', '--allow-empty', '-m', 'x')
                if now != name:
                    self.git('checkout', '-q', '-b', now)
                said = self.fll('setup')[1]
                self.assertIn(f'branches: [{want}]', self.files()[GITHUB].decode())
                self.assertIn(f'every push to {want}', said)

    def test_a_remark_is_no_check(self):
        self.write(GITLAB, '# TODO: run fll ci later\ntest:\n  script: [make]  # not fll ci\n')
        self.assertIn('has other work in it', self.fll('setup')[1])

    def test_one_file_for_every_ai(self):
        self.write('CLAUDE.md', 'Our rules.\n')
        os.symlink('CLAUDE.md', os.path.join(self.dir, 'AGENTS.md'))
        self.assertNotIn('Put the line', self.fll('setup')[1])
        self.assertTrue(os.path.islink(os.path.join(self.dir, 'AGENTS.md')))

    def test_held_to_one_version(self):
        """by the commit that pip installed, or else by a pipeline that stops when it gets another version"""
        mine = '{"url": "https://github.com/Pieter2406/fll-lang", "vcs_info": {"vcs": "git", "commit_id": "0123456789abcdef0123456789abcdef01234567"}}'
        for told, want in ((mine, '0123456789abcdef0123456789abcdef01234567'), ('{"url": "file:///home/a/fll-lang", "dir_info": {}}', ''), (None, ''), ('{', ''), ('[]', ''),
                           (mine.replace('Pieter2406', 'somebody'), ''), (mine.replace('fll-lang"', 'fll-lang.git"'), '0123456789abcdef0123456789abcdef01234567')):
            with self.subTest(told):
                self.assertEqual(setting_up.commit(told), want)
        for at, lines in (('a' * 40, 1), ('', 2)):
            got = setting_up.installs(at)
            self.assertEqual(len(got), lines)
            self.assertIn(f'fll-lang@{at or "main"}"', got[0])
        self.assertIn(f'= "fll {__version__}"', got[1])
        self.assertEqual(subprocess.run(['sh', '-c', got[1].replace('fll --version', f'echo fll {__version__}')]).returncode, 0)
        self.assertEqual(subprocess.run(['sh', '-c', got[1].replace('fll --version', 'echo fll 9.9.9')]).returncode, 1)

    def test_from_a_folder_inside(self):
        os.makedirs(os.path.join(self.dir, 'specs'))
        self.assertEqual(self.fll('setup', cwd=os.path.join(self.dir, 'specs'))[0], 0)
        self.assertEqual(set(self.files()), {GITHUB, 'AGENTS.md'})

    def test_what_others_wrote_stays(self):
        for ends in ('\n', '\r\n'):
            with self.subTest(repr(ends)):
                ours = f'# Our rules{ends}{ends}Always be kind.{ends}'
                self.write('AGENTS.md', ours)
                self.fll('setup')
                text = self.files()['AGENTS.md'].decode()
                self.assertTrue(text.startswith(ours))
                self.assertEqual(text.count('\n'), text.count(ends))
                text = text.replace('Ask what is missing', 'An older word') + f'{ends}And this after it.{ends}'      # an older piece, with something behind it
                self.write('AGENTS.md', text)
                self.assertIn('renewed', self.fll('setup')[1])
                now = self.files()['AGENTS.md'].decode()
                self.assertTrue(now.startswith(ours) and now.endswith(f'{ends}And this after it.{ends}'))
                self.assertNotIn('An older word', now)
                self.assertEqual(now.count(setting_up.FIRST), 1)

    def test_a_piece_without_its_end_is_left_alone(self):
        self.write('AGENTS.md', setting_up.PIECE.replace(setting_up.LAST, '') + 'Something of ours\n')
        was = self.files()['AGENTS.md']
        code, said = self.fll('setup')
        self.assertEqual((code, self.files()['AGENTS.md']), (0, was))
        self.assertIn('lost its first or last line', said)

    def test_a_pipeline_that_is_there_stays(self):
        self.write(GITHUB, 'name: ours\n')
        code, said = self.fll('setup')
        self.assertEqual((code, self.files()[GITHUB]), (0, b'name: ours\n'))
        self.assertIn('      - run: fll ci', said)                                          # what to put in it
        self.write(GITHUB, '# Written by `fll setup` of FLL 0.1.0. Ours\nrun: fll ci\n')
        said = self.fll('setup')[1]
        self.assertIn('was written for FLL 0.1.0', said)

    def test_gitlab(self):
        self.git('remote', 'add', 'origin', 'https://gitlab.com/a/b.git')
        self.fll('setup')
        self.assertEqual(set(self.files()), {GITLAB, 'AGENTS.md'})
        self.write(GITLAB, 'test:\n  script: [make]\n')
        self.assertIn('    - fll ci', self.fll('setup')[1])
        self.assertEqual(self.files()[GITLAB], b'test:\n  script: [make]\n')

    def test_looking_writes_nothing(self):
        code, said = self.fll('setup', '--look')
        self.assertEqual((code, self.files()), (0, {}))
        self.assertIn('fll guide language', said)
        self.assertIn('actions/checkout', said)

    def test_what_goes_wrong(self):
        self.write('AGENTS.md', 'caf\xe9', 'latin-1')
        for args, words in ((('--lok',), '--lok'), (('gone',), 'no such folder'), (('a', 'b'), 'does not know'), ((), 'no text')):
            with self.subTest(args):
                code, said = self.fll('setup', *args)
                self.assertEqual((code, words in said), (2, True), said)
                self.assertEqual(set(self.files()), {'AGENTS.md'})

    def test_without_git(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.fll('setup', cwd=d)[0], 0)
            self.assertTrue(os.path.exists(os.path.join(d, 'AGENTS.md')))

    def test_it_names_what_is_there(self):
        """every command and guide that the AI is told to use exists"""
        names = {n for tools in cli.TOOLS.values() for n in tools}
        said = re.findall(r'`fll (\w+)(?: ([\w-]+))?', setting_up.PIECE)
        self.assertGreater(len(said), 10)
        for name, next in said:
            self.assertIn(name, names)
            if name == 'guide':
                self.assertIn(next, guide.GUIDES)


if __name__ == '__main__':
    unittest.main()
