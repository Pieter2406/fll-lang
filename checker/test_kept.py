#!/usr/bin/env python3
"""What somebody wrote stays whole: a file that is written again is never left half, and a story goes into the spec itself only when it fits (F26 of self/fll.fll).
Run: python3 test_kept.py"""
import glob, json, os, resource, stat, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import increments
from fll import cli

APP = cli.START.format(name='Rooms', file='app.fll')


class Kept(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name
        self.write('app.fll', APP)

    def write(self, name, text):
        with open(os.path.join(self.dir, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def read(self, name='app.fll'):
        with open(os.path.join(self.dir, name), encoding='utf-8') as f:
            return f.read()

    def story(self, name, body, on=APP):
        self.write(name + '.fli', f'increment {name} for story "x", based on {increments.spec_hash(on)}\n{body}\n')

    def fll(self, *args, most=None):
        """most: no file may get longer than that, as on a disk that is full"""
        full = (lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (most, most))) if most else None
        r = subprocess.run([sys.executable, '-m', 'fll', *args], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT, 'PYTHONDONTWRITEBYTECODE': '1'}, preexec_fn=full)
        self.assertNotIn('Traceback', r.stderr)
        return r.returncode, r.stdout + r.stderr

    def test_what_a_tool_makes_is_not_left_half(self):
        """the tests of a story, the spec with its toggles and the check in an app: on a full disk the old ones are still there, every one of them"""
        self.story('ONE', '  toggle beta\n  add rule to book: requires people ≥ 1 else nobody [B5]')
        write = f"import sys; sys.path.insert(0, {os.path.join(ROOT, 'apptest')!r}); import pack; pack.write('out', dict(spec='', stories=[], rules=dict(), tests=list(range(9999))), dict())"
        for what, tool, names in (('story', lambda most: self.fll('story', 'app.fll', 'ONE.fli', '-o', 'out', most=most)[0], ('story.json', 'tests.json')),
                                  ('toggles', lambda most: self.fll('toggles', 'app.fll', 'ONE.fli', '-o', 'out/both.fll', most=most)[0], ('both.fll',)),
                                  ('pack', lambda most: self.python(write, most), ('kept.json.gz', 'rules.json', 'known.json', 'gate.py', 'play.py', 'README.md'))):
            with self.subTest(what):
                os.makedirs(os.path.join(self.dir, 'out'), exist_ok=True)
                for n in names:
                    self.write(f'out/{n}', 'old')
                self.assertNotEqual(tool(300), 0)
                self.assertEqual({n: self.read(f'out/{n}') for n in names}, dict.fromkeys(names, 'old'))
                self.assertEqual(glob.glob(os.path.join(self.dir, 'out', '*.new')), [])
                self.assertEqual(tool(None), 0)
                self.assertNotIn('old', [self.read(f'out/{n}') for n in names if n not in ('README.md', 'kept.json.gz')])

    def python(self, code, most):
        full = (lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (most, most))) if most else None
        return subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}, preexec_fn=full).returncode

    def test_a_disk_that_is_full(self):
        untidy = APP.replace('    requires people', '    requires  people').replace('glossary', 'glossary  ')
        self.story('ONE', '  add field to Room: floor count')
        self.fll('examples', 'gen', 'app.fll')
        for command, name, text in ((['tidy', 'app.fll'], 'app.fll', untidy), (['increments', 'apply', 'app.fll', 'ONE.fli'], 'app.fll', APP),
                                    (['examples', 'approve', 'app.fll'], 'app.examples.json', None)):
            with self.subTest(command[0]):
                if text:
                    self.write(name, text)
                was = self.read(name)
                code, said = self.fll(*command, most=len(was) // 2)
                self.assertEqual(code, 2, said)
                self.assertEqual(self.read(name), was)
                self.assertEqual([f for f in os.listdir(self.dir) if f not in ('app.fll', 'ONE.fli', 'app.examples.json')], [])      # and nothing left behind

    def test_the_history_stays_whole(self):
        self.story('ONE', '  add field to Room: floor count')
        self.assertEqual(self.fll('increments', 'apply', 'app.fll', 'ONE.fli')[0], 0)
        one, history = self.read(), self.read('app.history.json')
        self.story('TWO', '  # ' + 'a long remark ' * 100 + '\n  add field to Room: lift yes/no', one)
        code, said = self.fll('increments', 'apply', 'app.fll', 'TWO.fli', most=len(one) + 60)        # the spec fits, its history does not
        self.assertEqual((code, self.read('app.history.json')), (2, history), said)
        self.assertEqual(self.read(), one)                                   # a change without its history could never be taken back

    def test_the_file_keeps_what_it_is(self):
        """who may read it, and that it is a link to another place"""
        path = os.path.join(self.dir, 'app.fll')
        self.write('app.fll', APP.replace('glossary', 'glossary  '))
        os.chmod(path, 0o640)
        os.symlink('app.fll', os.path.join(self.dir, 'link.fll'))
        self.assertEqual(self.fll('tidy', 'link.fll')[0], 0)
        self.assertTrue(os.path.islink(os.path.join(self.dir, 'link.fll')))
        self.assertEqual((self.read(), stat.S_IMODE(os.stat(path).st_mode)), (APP, 0o640))

    def test_a_story_on_another_version(self):
        """a story written on the spec before others came: it may go in when it gets along with those, which stand in the history"""
        self.story('FLOOR', '  add field to Room: floor count')
        self.story('LIFT', '  add field to Room: lift yes/no')
        self.story('FEWER', '  set B2.requires to "people < room.seats", was "people ≤ room.seats"')
        self.story('MORE', '  set B2.requires to "people ≤ room.seats and people ≥ 1", was "people ≤ room.seats"')
        self.assertEqual(self.fll('increments', 'apply', 'app.fll', 'FLOOR.fli')[0], 0)
        code, said = self.fll('increments', 'apply', 'app.fll', 'LIFT.fli')
        self.assertEqual(code, 0, said)
        self.assertIn('gets along with what came since: FLOOR', said)
        self.assertEqual(self.fll('increments', 'apply', 'app.fll', 'FEWER.fli')[0], 0)
        was = self.read(), self.read('app.history.json')
        code, said = self.fll('increments', 'apply', 'app.fll', 'MORE.fli')
        self.assertEqual(code, 1, said)
        self.assertIn('FEWER', said)
        self.assertEqual((self.read(), self.read('app.history.json')), was)

    def test_a_spec_that_was_changed_by_hand(self):
        """nobody knows what came since: then the one who wrote the story looks"""
        self.story('ONE', '  add field to Room: floor count')
        self.write('app.fll', APP.replace('people ≤ room.seats', 'people < room.seats'))
        was = self.read()
        code, said = self.fll('increments', 'apply', 'app.fll', 'ONE.fli')
        self.assertEqual((code, self.read()), (1, was), said)
        self.assertIn(f'based on {increments.spec_hash(was)}', said)           # how to say that it was looked at
        code, said = self.fll('increments', 'apply', 'app.fll', 'ONE.fli', '-o', 'next.fll')
        self.assertEqual((code, self.read()), (0, was), said)                 # a file of its own, to look at
        code, said = self.fll('increments', 'apply', 'app.fll', 'ONE.fli', '--anyway')
        self.assertEqual(code, 0, said)
        self.assertIn('floor count', self.read())

    def test_a_story_that_makes_the_spec_wrong(self):
        self.story('BAD', '  retire B2')
        code, said = self.fll('increments', 'apply', 'app.fll', 'BAD.fli')
        self.assertEqual((code, self.read()), (1, APP), said)
        self.assertIn('I2 can be broken by book', said)
        self.assertEqual(glob.glob(os.path.join(self.dir, '*.history.json')), [])
        self.assertEqual(self.fll('increments', 'apply', 'app.fll', 'BAD.fli', '-o', 'next.fll')[0], 0)
        self.assertEqual(self.fll('increments', 'apply', 'app.fll', 'BAD.fli', '--anyway')[0], 0)
        self.story('MEND', '  add rule to book: requires people ≤ room.seats else too_small  [B9]', self.read())       # a spec that is wrong can be mended
        code, said = self.fll('increments', 'apply', 'app.fll', 'MEND.fli')
        self.assertEqual(code, 0, said)

    def test_taking_back(self):
        self.story('ONE', '  add rule to book: requires people ≥ 1 else nobody  [B9]')
        self.assertEqual(self.fll('increments', 'apply', 'app.fll', 'ONE.fli')[0], 0)
        self.assertEqual(self.fll('increments', 'revert', 'app.fll', 'ONE.fli')[0], 0)
        self.assertEqual(self.read(), APP)
        self.assertEqual([h['increment'] for h in json.loads(self.read('app.history.json'))], ['ONE', 'revert ONE'])

    def test_what_a_person_said_of_an_example(self):
        """the examples are made again, and those that a person approved or rejected stay as they were"""
        self.fll('examples', 'gen', 'app.fll')
        was = json.loads(self.read('app.examples.json'))
        was[0]['status'], was[1]['status'] = 'approved', 'rejected'
        self.write('app.examples.json', json.dumps(was))
        self.assertEqual(self.fll('examples', 'gen', 'app.fll')[0], 0)
        now = json.loads(self.read('app.examples.json'))
        self.assertEqual(now[:2], was[:2])
        self.assertEqual((len(now), len({e['id'] for e in now}), {e['status'] for e in now[2:]}), (len(was), len(was), {'proposed'}))

    def test_an_owner_all_the_same(self):
        self.write('fll-owners.txt', 'ann\n')
        self.story('ONE', '  retire B3')
        code, said = self.fll('increments', 'apply', 'app.fll', 'ONE.fli', '--anyway')
        self.assertEqual((code, self.read()), (1, APP), said)
        self.assertIn('only an owner (ann)', said)


if __name__ == '__main__':
    unittest.main()
